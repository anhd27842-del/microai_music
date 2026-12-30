"""
pipeline.py - MUSIC PIPELINE 18.0 (vòng khép kín chống nhạc dở).

Luồng chạy:
  1. Sinh giai điệu (model qua Composer/decoder, HOẶC FallbackComposer thuần Python)
  2. Cấu trúc + hoà âm (StructureEngine + HarmonyEngine)
  3. Chất lượng (QualityGate - 12 chiều)
  4. Sửa tự động (RepairEngine, tối đa 4 vòng)
  5. Nếu vẫn fail → FallbackComposer (lưới an toàn cuối cùng)
  6. Phối đa track (Arranger: melody/counter/comp/bass/arp/pad/drums)
  7. Ghi MIDI (midi_io.write_midi)

Chế độ --fallback: chạy thuần Python, không cần torch/mido/miditok,
không cần checkpoint .pt — thích hợp Termux/Android.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import theory as T
from .arranger import Arranger
from .constants import INSTRUMENTS
from .fallback_composer import FallbackComposer
from .harmony_engine import HarmonyEngine
from .midi_io import Track, write_midi
from .melody_shaper import MelodyShaper
from .quality_gate import QualityGate, PASS, QualityReport
from .remi_decoder import RemiDecoder
from .repair import RepairEngine
from .report import QualityReportWriter
from .rhythm_engine import RhythmEngine
from .structure_engine import StructureEngine
from .theory import Note


@dataclass
class PipelineResult:
    success: bool
    midi_path: str
    mp3_path: Optional[str]
    score: float
    report: QualityReport
    notes: List[Note]
    harmony: Any
    structure: Any
    tracks: List[Track]
    fallback_used: bool = False
    error: Optional[str] = None
    repair_log: List[Dict] = field(default_factory=list)

    def summary(self) -> str:
        return (f"{'FALLBACK' if self.fallback_used else 'MODEL'}  "
                f"score={self.score:.1f}/100  verdict={self.report.verdict}  "
                f"tracks={len(self.tracks)}  notes={len(self.notes)}")


class MusicPipeline:
    @classmethod
    def run(cls, spec, output_path: str,
            *,
            fallback: bool = False,
            model=None, tok=None, decoder=None,
            bos_id=None, eos_id=None, device=None,
            novelty_tracker=None,
            soundfont=None, mp3: bool = True,
            max_repair_rounds: int = 4,
            verbose: bool = True) -> PipelineResult:
        """
        Chạy toàn bộ luồng 18.0 và ghi file MIDI đầu ra.

        Parameters
        ----------
        spec : MusicSpec
        output_path : str
            Đường dẫn file MIDI đầu ra.
        fallback : bool
            Nếu True → dùng FallbackComposer thuần Python, không load model.
        model, tok, decoder, bos_id, eos_id, device
            Đối tượng model (chỉ dùng khi fallback=False).
        novelty_tracker : optional
        soundfont : str | None
        mp3 : bool
            Có chuyển sang MP3 sau khi ghi MIDI (cần fluidsynth/soundfont).
        max_repair_rounds : int
            Số vòng sửa tối đa của RepairEngine.
        verbose : bool
            In log tiến độ.
        """
        output_path = str(output_path)
        output_dir = Path(output_path).parent
        output_dir.mkdir(parents=True, exist_ok=True)

        bpb = float(getattr(spec, "beats_per_bar", 4.0))
        bpm = float(getattr(spec, "bpm", 120))
        rng = random.Random(getattr(spec, "seed", 0) or 0)

        # ---------------------------------------------------------- 1. Sinh giai điệu
        if fallback:
            if verbose:
                print("  🛡️  Chế độ FALLBACK (thuần Python, không cần checkpoint)")
            melody, harmony, structure = FallbackComposer.compose_with_harmony(
                spec, seed=rng.randint(0, 2**31 - 1),
                total_beats=spec.duration_sec * bpm / 60.0)
            fallback_used = True
        else:
            if model is None or tok is None or decoder is None:
                raise ValueError("Cần truyền model/tok/decoder khi fallback=False")
            from .composer import Composer
            composer = Composer(
                model=model, tok=tok, decoder=decoder, spec=spec,
                bos_id=bos_id, eos_id=eos_id, device=device,
                seed_val=rng.randint(0, 2**31 - 1),
                novelty_tracker=novelty_tracker)
            tokens = composer.compose()
            if decoder is None:
                decoder = RemiDecoder(tok)
            melody = decoder.extract_notes(tokens)
            if not melody or len(melody) < 8:
                if verbose:
                    print("  ⚠️ Model sinh quá ít nốt → chuyển FALLBACK")
                melody, harmony, structure = FallbackComposer.compose_with_harmony(
                    spec, seed=rng.randint(0, 2**31 - 1),
                    total_beats=spec.duration_sec * bpm / 60.0)
                fallback_used = True
            else:
                # Xây dựng cấu trúc + hoà âm từ giai điệu model đã sinh
                structure = StructureEngine.build(spec)
                harmony = HarmonyEngine.build_plan(spec, structure.spans, melody,
                                                   rng=rng)
                fallback_used = False

        if verbose:
            print(f"  🎼 Giai điệu: {len(melody)} nốt, "
                  f"{T.notes_end(melody):.1f} beats")

        # ---------------------------------------------------------- 2. Cấu trúc + hoà âm (nếu chưa có)
        if not fallback and harmony is None:
            structure = StructureEngine.build(spec)
            harmony = HarmonyEngine.build_plan(spec, structure.spans, melody,
                                               rng=rng)

        # ---------------------------------------------------------- 3. Chất lượng + 4. Sửa tự động
        tracks_provider = None  # sẽ gán sau khi có arranger
        rep = QualityGate.evaluate(melody, spec, harmony, structure)
        if verbose:
            print(f"  📊 Chất lượng ban đầu: {rep.total:.1f}/100 ({rep.verdict})")

        repair_log: List[Dict] = []
        cur_melody = list(melody)
        cur_rep = rep
        rounds = 0
        while cur_rep.verdict != PASS and rounds < max_repair_rounds:
            rounds += 1
            fixed, actions = RepairEngine.apply(
                cur_melody, spec, harmony, structure, cur_rep, rng)
            repair_log.append({"round": rounds, "actions": actions})
            if not actions:
                break
            new_rep = QualityGate.evaluate(fixed, spec, harmony, structure)
            if verbose:
                print(f"  🔧 Repair vòng {rounds}: {cur_rep.total:.1f} → "
                      f"{new_rep.total:.1f} ({new_rep.verdict}) [{', '.join(actions)}]")
            if new_rep.total <= cur_rep.total - 0.5 and rounds >= 2:
                break
            cur_melody, cur_rep = fixed, new_rep

        # ---------------------------------------------------------- 5. Lưới an toàn cuối cùng
        if cur_rep.verdict != PASS:
            if verbose:
                print("  🛡️  Vẫn chưa đạt chất lượng → dùng FallbackComposer")
            cur_melody, harmony, structure = FallbackComposer.compose_with_harmony(
                spec, seed=rng.randint(0, 2**31 - 1),
                total_beats=spec.duration_sec * bpm / 60.0)
            cur_rep = QualityGate.evaluate(cur_melody, spec, harmony, structure)
            fallback_used = True
            if verbose:
                print(f"  📊 Fallback score: {cur_rep.total:.1f}/100 ({cur_rep.verdict})")

        # ---------------------------------------------------------- 6. Phối đa track (Arranger)
        # Tạo bè đối bằng MelodyShaper (đi ngược chiều, tránh nghịch tai,
        # chỉ xuất hiện ở section cho phép theo SECTION_TEXTURE)
        counter: List[Note] = MelodyShaper.counter_melody(
            cur_melody, harmony, spec, structure.spans)

        tracks = Arranger.build(spec, cur_melody, harmony, structure,
                                counter=counter, rng=rng)
        if not tracks:
            # Fallback: ít nhất 1 track melody
            tr = Track("Melody", INSTRUMENTS.get(getattr(spec, "instrument", "piano"), 0), 0)
            tr.notes = cur_melody
            tracks = [tr]

        # ---------------------------------------------------------- 7. Ghi MIDI
        ok = write_midi(output_path, tracks, bpm=bpm,
                        time_signature=getattr(spec, "time_signature", (4, 4)),
                        markers=structure.markers if structure else None,
                        key_name=getattr(spec, "key", "C"))
        if not ok:
            return PipelineResult(
                success=False, midi_path=output_path, mp3_path=None,
                score=0.0, report=cur_rep, notes=cur_melody,
                harmony=harmony, structure=structure, tracks=tracks,
                fallback_used=fallback_used, error="write_midi thất bại",
                repair_log=repair_log)

        # MP3 (tùy chọn)
        mp3_path: Optional[str] = None
        if mp3:
            try:
                from .mp3_converter import MP3Converter
                mp3_candidate = output_path.rsplit(".", 1)[0] + ".mp3"
                if MP3Converter.convert(output_path, mp3_candidate,
                                        soundfont=soundfont):
                    mp3_path = mp3_candidate
            except Exception as e:  # pragma: no cover
                if verbose:
                    print(f"  ⚠️ Không chuyển MP3: {e}")

        # Ghi báo cáo JSON/CSV
        try:
            QualityReportWriter.write_json(
                [{"idx": 0, "seed": rng.randint(0, 2**31 - 1),
                  "path": output_path, "score": cur_rep.as_dict(),
                  "passes_filter": cur_rep.verdict == PASS,
                  "verdict": cur_rep.verdict,
                  "issues": cur_rep.issues, "hints": cur_rep.hints}],
                output_dir / "reports" / "pipeline.json")
        except Exception:
            pass

        return PipelineResult(
            success=True, midi_path=output_path, mp3_path=mp3_path,
            score=cur_rep.total, report=cur_rep, notes=cur_melody,
            harmony=harmony, structure=structure, tracks=tracks,
            fallback_used=fallback_used, error=None, repair_log=repair_log)
