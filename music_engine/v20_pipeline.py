"""v20_pipeline.py - Các chiến lược sinh nhạc thông minh & tối ưu mobile (v20.0).

Bao gồm:
  * #4  TwoStageGenerator: Coarse (khung nhịp/hợp âm) → Fine (nốt chi tiết)
  * #5  ChunkedStateCarry: chia đoạn 128-256 token + mang trạng thái KV-cache/bar/chord
  * #6  AdaptiveContextTemperature: intro thấp → chorus/drop cao → outro thấp + về nốt chủ
  * #7  NaturalLanguageSteering: parser offline dịch câu tiếng Việt/Anh thành chỉnh spec
  * #8  LocalizedCriticRepair: chấm lỗi theo từng ô nhịp và chỉ sửa đoạn lỗi
  * #10 SectionAwarePrompter: prompt điều kiện riêng cho từng section
  * #11 SelfPlaySelector: sinh 3 bản ngắn 8-16s, chọn bản tốt nhất làm mồi cho bản dài
  * #14 quick_mobile_menu: giao diện tối giản 1 màn hình cho điện thoại
  * #20 CurriculumConfig: cấu hình train curriculum cho model nhỏ (128 → 256 → 512)
"""
from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .constants import KEY_ROOTS, SCALES
from .theory_graph import ChordGuidedDecoder, MusicTheoryGraph, NoteTuple, parse_chord_symbol

# ============================================================================
# #4 Two-Stage Generation (Coarse -> Fine)
# ============================================================================
class TwoStageGenerator:
    """#4 Sinh nhạc 2 giai đoạn: khung thô Position/Bar/Chord → nốt chi tiết."""

    @staticmethod
    def build_coarse_skeleton(spec, chord_progression: str = "C-Am-F-G") -> List[Dict]:
        """Giai đoạn 1: sinh khung ô nhịp + hợp âm rất nhanh (thuần Python)."""
        bpm = float(getattr(spec, "bpm", 120))
        bpb = float(getattr(spec, "beats_per_bar", 4.0))
        dur = float(getattr(spec, "duration_sec", 30.0))
        total_beats = max(bpb, dur * bpm / 60.0)
        n_bars = max(2, int(round(total_beats / bpb)))
        guide = ChordGuidedDecoder(chord_progression, beats_per_bar=bpb)

        skeleton = []
        for bar in range(n_bars):
            chord_name, root_pc, chord_pcs = guide.chord_at_bar(bar)
            skeleton.append({
                "bar": bar,
                "start_beat": bar * bpb,
                "end_beat": (bar + 1) * bpb,
                "chord": chord_name,
                "root_pc": root_pc,
                "chord_pcs": sorted(chord_pcs),
            })
        return skeleton

    @classmethod
    def render_fine_notes(cls, spec, skeleton: Sequence[Dict],
                          seed: Optional[int] = None) -> List[NoteTuple]:
        """Giai đoạn 2: điền giai điệu chi tiết bám khung hợp âm."""
        rng = random.Random(seed if seed is not None else getattr(spec, "seed", 42))
        density = float(getattr(spec, "density", 1.0))
        key = getattr(spec, "key", "C")
        scale_type = getattr(spec, "scale_type", "major")
        root = KEY_ROOTS.get(key, 60)
        scale_pcs = {(root + i) % 12 for i in SCALES.get(scale_type, SCALES["major"])}
        bpb = float(getattr(spec, "beats_per_bar", 4.0))

        notes: List[NoteTuple] = []
        last_pitch = 60 + (root % 12)
        for seg in skeleton:
            chord_pcs = set(seg["chord_pcs"])
            n_notes = max(1, min(8, int(round(2 + density * 2))))
            step = bpb / n_notes
            candidates = [p for p in range(52, 80) if p % 12 in (chord_pcs | scale_pcs)]
            for i in range(n_notes):
                s = round(seg["start_beat"] + i * step, 4)
                d = round(max(0.25, step * rng.choice([0.75, 0.9, 1.0])), 4)
                near = [p for p in candidates if abs(p - last_pitch) <= 7] or candidates
                # Đầu ô nhịp ưu tiên nốt thuộc hợp âm
                if i == 0:
                    chord_near = [p for p in near if p % 12 in chord_pcs]
                    if chord_near:
                        near = chord_near
                p = rng.choice(near)
                vel = 78 if i == 0 else rng.randint(60, 92)
                notes.append((s, d, p, vel))
                last_pitch = p

        # Resolve nốt cuối về nốt chủ
        if notes:
            s, d, p, v = notes[-1]
            tonic_candidates = [c for c in range(48, 84) if c % 12 == (root % 12)]
            tonic = min(tonic_candidates, key=lambda c: abs(c - p))
            notes[-1] = (s, max(d, 1.0), tonic, v)
        return notes


# ============================================================================
# #5 Chunked Generation + State Carry
# ============================================================================
@dataclass
class ChunkState:
    chunk_index: int = 0
    bar_count: int = 0
    last_chord: str = "C"
    last_pitch: int = 60
    past_kv: Any = None
    tokens_generated: int = 0


class ChunkedStateCarry:
    """#5 Lập kế hoạch chia đoạn 128-256 token và mang trạng thái giữa các đoạn."""

    def __init__(self, chunk_tokens: int = 192, max_tokens: int = 2048,
                 chord_progression: str = "C-Am-F-G",
                 beats_per_bar: float = 4.0):
        self.chunk_tokens = max(64, min(512, int(chunk_tokens)))
        self.max_tokens = int(max_tokens)
        self.guide = ChordGuidedDecoder(chord_progression, beats_per_bar=beats_per_bar)
        self.state = ChunkState(last_chord=self.guide.chords[0])

    def next_chunk_size(self) -> int:
        remain = max(0, self.max_tokens - self.state.tokens_generated)
        return min(self.chunk_tokens, remain)

    def advance(self, n_tokens: int, bars_added: int = 1,
                last_pitch: Optional[int] = None, past_kv: Any = None) -> ChunkState:
        self.state.chunk_index += 1
        self.state.tokens_generated += int(n_tokens)
        self.state.bar_count += max(0, int(bars_added))
        chord_name, _, _ = self.guide.chord_at_bar(self.state.bar_count)
        self.state.last_chord = chord_name
        if last_pitch is not None:
            self.state.last_pitch = int(last_pitch)
        if past_kv is not None:
            self.state.past_kv = past_kv
        return self.state


# ============================================================================
# #6 Context-Aware Adaptive Temperature
# ============================================================================
class AdaptiveContextTemperature:
    """#6 Tự điều chỉnh temperature theo vị trí bài hát (intro/chorus/outro)."""

    @staticmethod
    def for_progress(progress: float, base_temp: float = 0.88,
                     section: Optional[str] = None) -> float:
        p = max(0.0, min(1.0, float(progress)))
        sec = (section or "").lower()
        if sec == "intro" or p < 0.15:
            delta = -0.14
        elif sec in ("chorus", "drop", "variation") or 0.40 <= p <= 0.75:
            delta = +0.10
        elif sec in ("outro", "coda") or p > 0.85:
            delta = -0.16
        else:
            delta = 0.0
        return round(max(0.50, min(1.35, base_temp + delta)), 3)

    @staticmethod
    def resolve_outro_to_tonic(notes: Sequence[NoteTuple], key: str = "C") -> List[NoteTuple]:
        """Ép nốt cuối của outro về nốt chủ để kết bài tự nhiên."""
        if not notes:
            return []
        out = list(notes)
        root_pc = KEY_ROOTS.get(key, 60) % 12
        s, d, p, v = out[-1]
        tonic = min(
            (cand for cand in range(48, 84) if cand % 12 == root_pc),
            key=lambda cand: abs(cand - p),
        )
        out[-1] = (s, max(d, 1.5), tonic, min(110, max(55, v)))
        return out


# ============================================================================
# #7 Offline Natural-Language Chat Steering
# ============================================================================
class NaturalLanguageSteering:
    """#7 Parser offline (regex + từ khóa) dịch yêu cầu tự nhiên thành chỉnh spec."""

    @staticmethod
    def parse_and_apply(text: str, spec) -> List[str]:
        t = (text or "").lower()
        changes: List[str] = []

        if any(k in t for k in ("buồn hơn", "u sầu", "sầu", "sad", "melanchol")):
            spec.mood = "buồn"
            spec.scale_type = "minor"
            if getattr(spec, "key", "C") == "C":
                spec.key = "Am"
                spec.root_pitch = KEY_ROOTS.get("Am", 69)
            spec.energy = max(0.2, getattr(spec, "energy", 0.5) - 0.15)
            spec.bpm = max(60, int(getattr(spec, "bpm", 100) - 10))
            changes.append("mood=buồn, scale=minor, giảm BPM")
        elif any(k in t for k in ("vui hơn", "tươi", "sáng hơn", "happy", "bright")):
            spec.mood = "vui"
            spec.scale_type = "major"
            spec.energy = min(0.95, getattr(spec, "energy", 0.5) + 0.15)
            changes.append("mood=vui, scale=major, tăng năng lượng")
        elif any(k in t for k in ("sôi động", "mạnh hơn", "bùng nổ", "energetic", "drop")):
            spec.mood = "sôi động"
            spec.energy = min(1.0, getattr(spec, "energy", 0.5) + 0.25)
            spec.density = min(1.8, getattr(spec, "density", 1.0) * 1.2)
            changes.append("mood=sôi động, tăng energy & density")
        elif any(k in t for k in ("nhẹ nhàng", "thư giãn", "chill", "êm", "calm", "soft")):
            spec.mood = "thư giãn"
            spec.energy = max(0.2, getattr(spec, "energy", 0.5) - 0.2)
            spec.density = max(0.5, getattr(spec, "density", 1.0) * 0.8)
            changes.append("mood=thư giãn, giảm energy & density")

        if any(k in t for k in ("thêm trống", "có trống", "bật trống", "add drum", "drums")):
            spec.use_drums = True
            changes.append("bật trống")
        elif any(k in t for k in ("bỏ trống", "tắt trống", "không trống", "no drum")):
            spec.use_drums = False
            changes.append("tắt trống")

        if any(k in t for k in ("nhanh hơn", "faster", "tăng tốc")):
            spec.bpm = min(200, int(getattr(spec, "bpm", 100) + 15))
            changes.append(f"tăng BPM → {spec.bpm}")
        elif any(k in t for k in ("chậm hơn", "slower", "giảm tốc")):
            spec.bpm = max(60, int(getattr(spec, "bpm", 100) - 15))
            changes.append(f"giảm BPM → {spec.bpm}")

        bpm_match = re.search(r"\b(\d{2,3})\s*bpm\b", t)
        if bpm_match:
            val = max(60, min(200, int(bpm_match.group(1))))
            spec.bpm = val
            changes.append(f"đặt BPM={val}")

        for inst in ("piano", "epiano", "guitar", "strings", "synth", "pad", "organ"):
            if inst in t:
                spec.instrument = inst
                changes.append(f"instrument={inst}")
                break

        return changes


# ============================================================================
# #8 Localized Music Critic Repair
# ============================================================================
class LocalizedCriticRepair:
    """#8 Phát hiện và chỉ sửa các ô nhịp bị lỗi (nhảy quãng, ngoài scale, quá thưa)."""

    @staticmethod
    def repair_failing_bars(notes: Sequence[NoteTuple], spec,
                            chord_progression: str = "C-Am-F-G",
                            max_leap: int = 12) -> Tuple[List[NoteTuple], List[int]]:
        if not notes:
            return [], []
        bpb = float(getattr(spec, "beats_per_bar", 4.0))
        guide = ChordGuidedDecoder(chord_progression, beats_per_bar=bpb, strict=True)
        graph = MusicTheoryGraph(
            key=getattr(spec, "key", "C"),
            scale_type=getattr(spec, "scale_type", "major"),
            max_leap=max_leap,
            chord_guide=guide,
        )

        # Gom note theo bar
        bars: Dict[int, List[NoteTuple]] = {}
        for n in sorted(notes, key=lambda x: x[0]):
            bi = int(max(0.0, n[0]) // bpb)
            bars.setdefault(bi, []).append(n)

        repaired: List[NoteTuple] = []
        fixed_bars: List[int] = []
        for bi in sorted(bars.keys()):
            bnotes = bars[bi]
            has_big_leap = any(
                abs(bnotes[i][2] - bnotes[i - 1][2]) > max_leap
                for i in range(1, len(bnotes))
            )
            has_off_scale = any(n[2] % 12 not in graph.scale_pcs for n in bnotes)
            if has_big_leap or has_off_scale:
                fixed = graph.filter_notes(bnotes, beats_per_bar=bpb)
                repaired.extend(fixed)
                fixed_bars.append(bi)
            else:
                repaired.extend(bnotes)

        return sorted(repaired, key=lambda x: x[0]), fixed_bars


# ============================================================================
# #10 Section-Aware Prompting
# ============================================================================
class SectionAwarePrompter:
    """#10 Sinh prompt điều kiện riêng cho từng section (intro/verse/chorus/outro)."""

    SECTION_MOOD_OVERRIDE = {
        "intro": "thư giãn",
        "break": "thư giãn",
        "outro": "thư giãn",
        "coda": "lãng mạn",
        "chorus": "sôi động",
        "drop": "sôi động",
        "build": "epic",
    }

    @classmethod
    def build_section_prompt(cls, spec, section_name: str,
                             bos_id: Optional[int] = None) -> List[int]:
        from .conditioning import ConditioningBuilder, MOOD_MAP

        base = ConditioningBuilder.build_prompt(spec, bos_id=bos_id)
        sec = (section_name or "").lower()
        override_mood = cls.SECTION_MOOD_OVERRIDE.get(sec)
        if override_mood and override_mood in MOOD_MAP and len(base) >= 2:
            base[1] = MOOD_MAP[override_mood]
        try:
            from microai_music import SECTION_TOKENS
            if sec in SECTION_TOKENS:
                base.append(int(SECTION_TOKENS[sec]))
        except Exception:
            pass
        return base


# ============================================================================
# #11 Self-Play / Mini Self-Critique
# ============================================================================
class SelfPlaySelector:
    """#11 Sinh 3 bản ngắn 8-16s, chấm điểm chọn seed tốt nhất làm mồi cho bản dài."""

    @staticmethod
    def pick_best_seed(spec, n_trials: int = 3, preview_sec: float = 12.0,
                       chord_progression: str = "C-Am-F-G") -> Dict:
        from .quality_gate import QualityGate
        from .structure_engine import StructureEngine
        from .harmony_engine import HarmonyEngine

        base_seed = int(getattr(spec, "seed", 42) or 42)
        orig_dur = float(getattr(spec, "duration_sec", 30.0))
        spec.duration_sec = max(8.0, min(16.0, float(preview_sec)))

        trials = []
        try:
            for i in range(max(1, int(n_trials))):
                seed = base_seed + i * 777
                skel = TwoStageGenerator.build_coarse_skeleton(spec, chord_progression)
                notes = TwoStageGenerator.render_fine_notes(spec, skel, seed=seed)
                struct = StructureEngine.build(spec)
                harmony = HarmonyEngine.build_plan(spec, struct.spans, notes,
                                                   rng=random.Random(seed))
                rep = QualityGate.evaluate(notes, spec, harmony, struct)
                trials.append({
                    "seed": seed,
                    "score": round(float(rep.total), 1),
                    "verdict": rep.verdict,
                    "n_notes": len(notes),
                })
        finally:
            spec.duration_sec = orig_dur

        best = max(trials, key=lambda x: x["score"])
        return {"best": best, "trials": trials}


# ============================================================================
# #14 Minimalist Mobile Quick UI
# ============================================================================
def quick_mobile_menu(args):
    """#14 Giao diện tối giản 1 màn hình cho điện thoại (chọn nhanh → sinh 8s/kéo dài)."""
    from . import ui
    from .ui import C, Menu

    ui.header("QUICK STUDIO · MOBILE (v20.0)", "🎹", C.BRIGHT_CYAN)
    mood = ui.prompt("Mood (thư giãn / vui / buồn / sôi động / epic)", args.mood or "thư giãn")
    key = ui.prompt("Key (C / Am / Dm / Em / F / G)", args.key or "C")
    bpm = int(ui.prompt("BPM (60-200)", str(args.bpm or 90),
                        lambda v: 60 <= int(v) <= 200))
    chords = ui.prompt("Vòng hợp âm", getattr(args, "chords", None) or "C-Am-F-G")

    action = Menu(
        "HÀNH ĐỘNG NHANH",
        [
            ("short", "⚡ Sinh 8 giây nghe ngay", "Tốc độ nhanh trên điện thoại"),
            ("extend", "➕ Lưu & Kéo dài (24 giây)", "Sinh bản đầy đủ với cấu trúc"),
        ],
        back_label="Quay lại",
    ).ask()

    args.mood = mood
    args.key = key if key in KEY_ROOTS else "C"
    args.bpm = bpm
    args.chords = chords
    args.duration = 8.0 if action == "short" else 24.0
    args.batch = 2 if action == "short" else 4
    args.idea = f"nhạc {mood} tông {args.key} {bpm}bpm"
    return args


# ============================================================================
# #20 Curriculum Config for Small Mobile Models
# ============================================================================
class CurriculumConfig:
    """#20 Lộ trình curriculum train model nhỏ (dim 256-512) trên thiết bị yếu."""

    @staticmethod
    def build_stages(max_seq_len: int = 512) -> List[Dict]:
        stages = [
            {"name": "stage_1_short", "seq_len": min(128, max_seq_len), "position_loss_weight": 0.8},
            {"name": "stage_2_medium", "seq_len": min(256, max_seq_len), "position_loss_weight": 1.2},
            {"name": "stage_3_full", "seq_len": max_seq_len, "position_loss_weight": 1.8},
        ]
        return stages
