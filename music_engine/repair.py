"""
repair.py - VÒNG LẶP SỬA NHẠC TỰ ĐỘNG (closed-loop self-healing).

Thay vì "sinh xong thấy dở vẫn xuất", pipeline mới chạy:
    sinh → giải mã → chấm điểm → SỬA theo gợi ý → chấm lại → (lặp)
RepairEngine áp dụng đúng các phép sửa mà QualityGate gợi ý, mỗi vòng
đều đo lại để bảo đảm điểm tăng (không sửa làm nhạc tệ hơn).
"""
from __future__ import annotations

import random
from typing import Dict, List, Optional, Sequence, Tuple

from . import theory as T
from .constants import SECTION_RHYTHM
from .harmony_engine import HarmonyEngine
from .melody_shaper import MelodyShaper
from .quality_gate import QualityGate, QualityReport, PASS
from .rhythm_engine import RhythmEngine
from .theory import Note


class RepairEngine:
    MAX_ROUNDS = 4

    # ------------------------------------------------------------------
    @classmethod
    def apply(cls, melody: Sequence[Note], spec, harmony, structure,
              report: QualityReport, rng: Optional[random.Random] = None
              ) -> Tuple[List[Note], List[str]]:
        rng = rng or random.Random(getattr(spec, "seed", 0) or 0)
        out = list(melody)
        done: List[str] = []
        hints = set(report.hints)
        bpb = float(getattr(spec, "beats_per_bar", 4.0))
        grid = RhythmEngine.adaptive_grid(spec)
        root = harmony.root if harmony else getattr(spec, "root_pitch", 60)
        scale = harmony.scale_type if harmony else getattr(spec, "scale_type", "major")

        if "regenerate_longer" in hints or "extend_sections" in hints:
            target = (structure.total_beats if structure
                      else spec.duration_sec * spec.bpm / 60.0)
            out = cls.extend(out, spec, harmony, structure, target, rng)
            done.append("extend")

        if "quantize" in hints or report.metrics.get("grid_ratio", 1) < 0.9:
            out = RhythmEngine.quantize(out, grid, strength=1.0)
            out = RhythmEngine.normalize_durations(out, grid, max_dur=bpb * 2)
            done.append("quantize")

        if "resolve_overlaps" in hints or report.metrics.get("overlap_ratio", 0) > 0.05:
            out = RhythmEngine.dedupe(out)
            out = RhythmEngine.resolve_overlaps(out, polyphony=1)
            done.append("resolve_overlaps")

        if "snap_scale" in hints:
            out, n = MelodyShaper.to_scale_and_range(out, spec, root, scale)
            done.append(f"snap_scale({n})")

        if "harmonize" in hints and harmony:
            out, info = HarmonyEngine.harmonize_melody(out, harmony, spec,
                                                       max_dist=3, strong_only=False)
            done.append(f"harmonize({info['fixed']})")

        if "fill_gaps" in hints:
            filler = MelodyShaper.gap_filler(spec, root, scale)
            out = RhythmEngine.close_gaps(out, max_gap=bpb, grid=grid, filler=filler)
            done.append("fill_gaps")

        if "break_monotony" in hints or "vary_pitch" in hints:
            out, n = MelodyShaper.break_monotony(out, spec, root, scale, max_run=2)
            done.append(f"break_monotony({n})")

        if "develop_motif" in hints:
            out = cls.diversify_repetition(out, spec, root, scale, rng)
            done.append("develop_motif")

        if "balance_motion" in hints or "compress_range" in hints:
            out, info = MelodyShaper.balance_motion(out, spec, root, scale)
            done.append(f"balance_motion({info['leaps_fixed']})")

        if "polish" in hints or "fix_ending" in hints or "fix_cadence" in hints:
            out, _ = MelodyShaper.shape_phrases(out, spec, 2, root, scale)
            if harmony:
                out, n = MelodyShaper.cadence(out, harmony, spec)
                done.append(f"cadence({n})")
            done.append("polish")

        if "apply_dynamics" in hints and structure:
            out = [(s, d, p, T.iclip(58 + 46 * structure.dynamic_at(s)
                                     + rng.uniform(-4, 4), 32, 120))
                   for (s, d, p, v) in out]
            done.append("apply_dynamics")

        out = RhythmEngine.resolve_overlaps(T.sort_notes(out), polyphony=1)
        return out, done

    # ------------------------------------------------------------------
    @classmethod
    def extend(cls, melody: Sequence[Note], spec, harmony, structure,
               target_beats: float, rng: Optional[random.Random] = None) -> List[Note]:
        """
        Kéo dài nhạc tới đúng cấu trúc bằng PHÁT TRIỂN MOTIF (không lặp thô).
        Đây là lớp chống "nhạc cụt 3 giây" hiệu quả nhất.
        """
        rng = rng or random.Random(0)
        ordered = T.sort_notes(melody)
        if not ordered:
            return ordered
        bpb = float(getattr(spec, "beats_per_bar", 4.0))
        root = harmony.root if harmony else getattr(spec, "root_pitch", 60)
        scale = harmony.scale_type if harmony else getattr(spec, "scale_type", "major")
        cur_end = T.notes_end(ordered)
        if cur_end >= target_beats * 0.95:
            return ordered
        motif = MelodyShaper.extract_motif(ordered, root, 8)
        if not motif:
            return ordered
        low, high = MelodyShaper.tessitura(spec)
        transforms = ["transpose_up", "sequence", "invert", "augment",
                      "transpose_down", "retrograde", "original"]
        out = list(ordered)
        k = 0
        cursor = T.snap(cur_end, bpb / 2)
        guard = 0
        while cursor < target_beats - 0.5 and guard < 256:
            guard += 1
            kind = transforms[k % len(transforms)]
            span_name = "verse"
            if structure:
                sp = structure.section_at(cursor)
                if sp:
                    span_name = sp.name
            chunk = MelodyShaper.develop_motif(motif, kind, root, scale, cursor,
                                               velocity=86, low=low, high=high)
            if not chunk:
                break
            # áp khuôn nhịp của section để đoạn nối có groove
            tmpl = SECTION_RHYTHM.get(span_name, "pop_verse")
            chunk = RhythmEngine.apply_template(chunk, tmpl, bpb, cursor)
            chunk = [n for n in chunk if n[0] < target_beats]
            if harmony:
                chunk, _ = HarmonyEngine.harmonize_melody(chunk, harmony, spec, 3)
            out.extend(chunk)
            end = T.notes_end(chunk)
            cursor = max(cursor + bpb, T.snap(end, bpb / 2))
            k += 1
        out = RhythmEngine.resolve_overlaps(T.sort_notes(out), polyphony=1)
        # kết bài tử tế
        if harmony and out:
            out, _ = MelodyShaper.cadence(out, harmony, spec)
        return out

    # ------------------------------------------------------------------
    @classmethod
    def diversify_repetition(cls, melody: Sequence[Note], spec, root, scale,
                             rng: random.Random) -> List[Note]:
        """Chèn biến tấu vào các đoạn lặp chuỗi quãng giống nhau."""
        ordered = T.sort_notes(melody)
        if len(ordered) < 16:
            return ordered
        ivs = T.intervals(ordered)
        n = 4
        seen: Dict[Tuple[int, ...], int] = {}
        out = list(ordered)
        low, high = MelodyShaper.tessitura(spec)
        for i in range(len(ivs) - n + 1):
            gram = tuple(ivs[i:i + n])
            seen[gram] = seen.get(gram, 0) + 1
            if seen[gram] >= 3:
                j = i + n
                if j < len(out):
                    s, d, p, v = out[j]
                    step = rng.choice([-4, -3, 3, 4, 5])
                    cand = T.nearest_scale_pitch(p + step, root, scale, low, high)
                    out[j] = (s, d, cand, v)
                    seen[gram] = 0
        return out

    # ------------------------------------------------------------------
    @classmethod
    def loop(cls, melody: Sequence[Note], spec, harmony, structure,
             tracks_provider=None, novelty_tracker=None,
             max_rounds: Optional[int] = None, verbose=True
             ) -> Tuple[List[Note], QualityReport, List[Dict]]:
        """
        Vòng lặp sửa: chấm → sửa → chấm lại. Dừng khi PASS hoặc hết vòng.
        tracks_provider(melody) -> list[Track] để chấm cả bản phối.
        """
        rng = random.Random(getattr(spec, "seed", 0) or 0)
        rounds = max_rounds or cls.MAX_ROUNDS
        log: List[Dict] = []
        cur = list(melody)
        tracks = tracks_provider(cur) if tracks_provider else None
        rep = QualityGate.evaluate(cur, spec, harmony, structure, tracks,
                                   novelty_tracker)
        log.append({"round": 0, "score": rep.total, "verdict": rep.verdict,
                    "actions": ["initial"]})
        best = (rep.total, list(cur), rep)
        for r in range(1, rounds + 1):
            if rep.verdict == PASS:
                break
            fixed, actions = cls.apply(cur, spec, harmony, structure, rep, rng)
            if not actions:
                break
            tracks = tracks_provider(fixed) if tracks_provider else None
            new_rep = QualityGate.evaluate(fixed, spec, harmony, structure, tracks,
                                           novelty_tracker)
            log.append({"round": r, "score": new_rep.total,
                        "verdict": new_rep.verdict, "actions": actions})
            if verbose:
                print(f"     🔧Repair vòng {r}: {rep.total:.1f} → {new_rep.total:.1f} "
                      f"({new_rep.verdict}) [{', '.join(actions)}]")
            if new_rep.total > best[0]:
                best = (new_rep.total, list(fixed), new_rep)
            if new_rep.total <= rep.total - 0.5 and r >= 2:
                break  # sửa không tiến bộ → dừng, giữ bản tốt nhất
            cur, rep = fixed, new_rep
        return best[1], best[2], log