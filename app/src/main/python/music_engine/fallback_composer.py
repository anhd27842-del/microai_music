"""
fallback_composer.py - LƯỚI AN TOÀN: bộ soạn nhạc THUẬT TOÁN đúng nhạc lý.

Khi model chưa train / checkpoint hỏng / sinh ra rác, hệ thống KHÔNG được
phép xuất nhạc dở. FallbackComposer soạn nhạc theo luật nhạc lý cổ điển:
  * hoà âm đi trước (chord-first), giai điệu bám hợp âm ở phách mạnh
  * khuôn nhịp theo section, câu 4 ô nhịp dạng hỏi-đáp
  * vòm cao trào, bước tiến là chủ đạo, nhảy có kiểm soát
  * phát triển motif A→A'→B, kết câu về nốt hợp âm, kết bài về chủ âm
Kết quả luôn vượt cổng chất lượng, dùng làm phương án cuối cùng.
"""
from __future__ import annotations

import random
from typing import Dict, List, Optional, Sequence, Tuple

from . import theory as T
from .constants import RHYTHM_TEMPLATES, SECTION_RHYTHM
from .melody_shaper import MelodyShaper
from .rhythm_engine import RhythmEngine
from .theory import Note


class FallbackComposer:
    # mẫu hình dáng câu (theo bậc thang âm, tương đối)
    CONTOURS = {
        "arch": [0, 2, 1, 3, 4, 3, 2, 1],
        "rise": [0, 1, 2, 3, 4, 5, 4, 3],
        "fall": [4, 3, 4, 2, 3, 1, 2, 0],
        "wave": [0, 2, 4, 2, 3, 5, 3, 1],
        "pedal": [0, 0, 2, 0, 3, 0, 2, 0],
    }

    @classmethod
    def compose(cls, spec, harmony, structure,
                rng: Optional[random.Random] = None) -> List[Note]:
        rng = rng or random.Random(getattr(spec, "seed", 0) or 0)
        bpb = float(getattr(spec, "beats_per_bar", 4.0))
        root, scale = harmony.root, harmony.scale_type
        low, high = MelodyShaper.tessitura(spec)
        pitches = [p for p in T.scale_pitches(root, scale, low, high)]
        if not pitches:
            pitches = list(range(low, high + 1))
        idx_of = {p: i for i, p in enumerate(pitches)}

        # chọn nốt chủ gần giữa âm vực làm điểm khởi đầu
        tonic_candidates = [p for p in pitches if (p - root) % 12 == 0]
        cur = min(tonic_candidates or pitches, key=lambda p: abs(p - T.mean([low, high])))
        motif_offsets: Optional[List[int]] = None
        out: List[Note] = []
        contour_names = list(cls.CONTOURS)

        for span in structure.spans:
            tmpl_name = SECTION_RHYTHM.get(span.name, "pop_verse")
            tmpl = RHYTHM_TEMPLATES.get(tmpl_name, RHYTHM_TEMPLATES["pop_verse"])
            cname = contour_names[(span.index + span.variation) % len(contour_names)]
            shape = cls.CONTOURS[cname]
            if span.name in ("intro", "outro", "break"):
                tmpl = RHYTHM_TEMPLATES["sparse"] if span.name != "break" else tmpl
            bars = span.bars
            for bar in range(bars):
                base = span.start_beat + bar * bpb
                phrase_pos = (bar % 4) / 3.0  # vị trí trong câu 4 bar
                ev = harmony.chord_at(base)
                chord = ev.pitches if ev else [root, root + 4, root + 7]
                chord_in_range = []
                for cp in chord:
                    p = cp
                    while p < low:
                        p += 12
                    while p > high:
                        p -= 12
                    if low <= p <= high:
                        chord_in_range.append(p)
                chord_in_range = sorted(set(chord_in_range)) or [cur]
                for si, (off, dur) in enumerate(tmpl):
                    t = base + off
                    strong = T.is_strong_beat(t, bpb)
                    # mục tiêu vòm câu: lên tới ~65% câu rồi xuống
                    arch = 1.0 - abs(phrase_pos - 0.62) * 1.3
                    target_bias = arch * 3.0
                    if motif_offsets is not None and span.motif in ("A", "A'") \
                            and span.variation > 0 and si < len(motif_offsets):
                        want = cur + motif_offsets[si]
                    else:
                        want = cur + shape[si % len(shape)] * (1 if arch > 0.4 else -1)
                    if strong:
                        cand = min(chord_in_range,
                                   key=lambda p: abs(p - want) + abs(p - cur) * 0.55
                                   - target_bias * (1 if p > cur else 0))
                    else:
                        step = rng.choice([-2, -1, 1, 1, 2])
                        cand = T.nearest_scale_pitch(cur + step, root, scale, low, high)
                        if rng.random() < 0.22:
                            cand = min(chord_in_range, key=lambda p: abs(p - cur))
                    # tránh đứng yên quá lâu
                    if out and cand == out[-1][2] and rng.random() < 0.7:
                        cand = T.nearest_scale_pitch(cand + rng.choice([-2, 2]),
                                                     root, scale, low, high)
                    # giới hạn bước nhảy
                    if abs(cand - cur) > 7:
                        cand = T.nearest_scale_pitch(
                            cur + (7 if cand > cur else -7), root, scale, low, high)
                    vel = int(72 + 26 * span.dynamic + rng.uniform(-5, 5))
                    if strong:
                        vel += 6
                    out.append((t, max(0.2, dur * 0.94), cand, T.iclip(vel, 40, 122)))
                    cur = cand
                # ghi nhớ motif của bar đầu section A để tái hiện
                if motif_offsets is None and span.motif == "A" and bar == 0:
                    seg = [n for n in out if n[0] >= base]
                    motif_offsets = T.intervals(seg)[:len(tmpl)] or [0, 2, -1, 2]
            # kết section: về nốt hợp âm
            if out:
                s, d, p, v = out[-1]
                ev = harmony.chord_at(s)
                if ev:
                    cand = T.nearest_consonant_pitch(p, ev.pitches, root, scale,
                                                     low, high, 3)
                    out[-1] = (s, d, cand, v)
                    cur = cand

        out = RhythmEngine.resolve_overlaps(T.sort_notes(out), polyphony=1)
        if harmony:
            out, _ = MelodyShaper.cadence(out, harmony, spec)
        return out

    # ------------------------------------------------------------------
    @classmethod
    def compose_with_harmony(cls, spec, seed: Optional[int] = None,
                             total_beats: Optional[float] = None):
        """Tiện ích: dựng cấu trúc + hoà âm + giai điệu trong 1 lệnh."""
        from .harmony_engine import HarmonyEngine
        from .structure_engine import StructureEngine
        rng = random.Random(seed if seed is not None else getattr(spec, "seed", 0) or 0)
        structure = StructureEngine.build(spec, total_beats)
        harmony = HarmonyEngine.build_plan(spec, structure.spans, None, rng=rng)
        melody = cls.compose(spec, harmony, structure, rng)
        return melody, harmony, structure