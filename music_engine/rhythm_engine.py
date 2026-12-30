"""
rhythm_engine.py - LỚP CHỐNG NHẠC LOẠN NHỊP / RỜI RẠC.

Vấn đề bản cũ: decoder tự bịa thời điểm nốt (cur_beat += dur, cộng 0.5 khi
nốt gần nhau), bar_snap chỉ làm tròn onset mà không sửa duration ⇒ nốt chồng
chéo, khoảng lặng vô lý, MIDI sanitizer còn kẹp delta-time về 0.

Lớp mới xử lý nhịp theo đúng thứ tự nghiệp vụ:
  1. Lượng tử hoá onset theo lưới thích ứng (1/8 cho nhạc chậm, 1/16 cho nhanh).
  2. Chuẩn hoá duration về bội số lưới, giữ legato hợp lý.
  3. Gỡ chồng nốt trong cùng bè (monophonic) - hợp âm chỉ cho phép ở bè đệm.
  4. Kiểm soát khoảng lặng: nối nốt hoặc đánh dấu để MelodyShaper lấp nốt.
  5. Khuôn nhịp (rhythm template) theo section khi nhịp quá hỗn loạn.
  6. Humanize/swing CÓ SEED để tái lập, không phá lưới nhịp.
"""
from __future__ import annotations

import math
import random
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from . import theory as T
from .constants import RHYTHM_TEMPLATES
from .theory import Note


class RhythmEngine:
    # ------------------------------------------------------------------
    @staticmethod
    def adaptive_grid(spec) -> float:
        bpm = float(getattr(spec, "bpm", 100))
        energy = float(getattr(spec, "energy", 0.5))
        if bpm >= 140 or energy >= 0.8:
            return 0.25
        if bpm <= 75:
            return 0.5
        return 0.25 if energy > 0.5 else 0.5

    # ------------------------------------------------------------------
    @staticmethod
    def quantize(notes: Sequence[Note], grid=0.25, strength=1.0,
                 keep_swing=False) -> List[Note]:
        if not notes or grid <= 0:
            return list(notes)
        out = []
        for (s, d, p, v) in notes:
            target = T.snap(s, grid)
            s2 = s + (target - s) * T.clip(strength, 0.0, 1.0)
            if keep_swing and abs((s / grid) % 2 - 1) < 0.3:
                s2 = s  # giữ nốt swing lệch có chủ đích
            out.append((max(0.0, s2), d, p, v))
        return T.sort_notes(out)

    # ------------------------------------------------------------------
    @staticmethod
    def normalize_durations(notes: Sequence[Note], grid=0.25, max_dur=4.0,
                            min_dur=0.25, legato=0.92) -> List[Note]:
        if not notes:
            return []
        out = []
        for (s, d, p, v) in notes:
            d2 = max(min_dur, T.snap(max(d, min_dur), grid))
            d2 = min(d2, max_dur)
            out.append((s, max(min_dur, d2 * legato), p, v))
        return out

    # ------------------------------------------------------------------
    @staticmethod
    def resolve_overlaps(notes: Sequence[Note], min_gap=0.02,
                         polyphony=1) -> List[Note]:
        """
        polyphony=1: bè đơn (melody/bass) - nốt trước bị cắt khi nốt sau vào.
        polyphony>1: cho phép tối đa N nốt chồng (bè đệm), gỡ nốt trùng cao độ.
        """
        if not notes:
            return []
        ordered = T.sort_notes(notes)
        out: List[Note] = []
        active: List[List] = []  # [index_in_out, end, pitch]
        for (s, d, p, v) in ordered:
            active = [a for a in active if a[1] > s + 1e-6]
            same = [a for a in active if a[2] == p]
            if same:
                # trùng cao độ đang ngân → kéo dài nốt cũ, bỏ nốt mới
                a = same[0]
                os_, od, op, ov = out[a[0]]
                new_end = max(a[1], s + d)
                out[a[0]] = (os_, new_end - os_, op, max(ov, v))
                a[1] = new_end
                continue
            if len(active) >= polyphony:
                active.sort(key=lambda a: a[1])
                for a in active[:len(active) - polyphony + 1]:
                    os_, od, op, ov = out[a[0]]
                    cut = max(0.05, s - min_gap - os_)
                    out[a[0]] = (os_, min(od, cut), op, ov)
                    a[1] = os_ + min(od, cut)
                active = [a for a in active if a[1] > s + 1e-6]
            out.append((s, d, p, v))
            active.append([len(out) - 1, s + d, p])
        return T.sort_notes([n for n in out if n[1] >= 0.04])

    # ------------------------------------------------------------------
    @staticmethod
    def dedupe(notes: Sequence[Note], tol=0.03) -> List[Note]:
        out: List[Note] = []
        for n in T.sort_notes(notes):
            if out and out[-1][2] == n[2] and abs(out[-1][0] - n[0]) < tol:
                continue
            out.append(n)
        return out

    # ------------------------------------------------------------------
    @staticmethod
    def gap_report(notes: Sequence[Note], max_gap=2.0) -> List[Tuple[float, float]]:
        """Các khoảng lặng vượt ngưỡng: (start_of_silence, length)."""
        ordered = T.sort_notes(notes)
        gaps = []
        for i in range(1, len(ordered)):
            prev_end = ordered[i - 1][0] + ordered[i - 1][1]
            if ordered[i][0] - prev_end > max_gap:
                gaps.append((prev_end, ordered[i][0] - prev_end))
        return gaps

    # ------------------------------------------------------------------
    @staticmethod
    def close_gaps(notes: Sequence[Note], max_gap=2.0, grid=0.25,
                   filler: Optional[Callable[[float, float, int], List[Note]]] = None
                   ) -> List[Note]:
        """
        Nối/lấp khoảng lặng dài. Nếu có filler(start, length, last_pitch)
        thì chèn nốt đi nối; không thì kéo dài nốt trước (legato).
        """
        ordered = T.sort_notes(notes)
        if len(ordered) < 2:
            return ordered
        out: List[Note] = [ordered[0]]
        for i in range(1, len(ordered)):
            s, d, p, v = ordered[i]
            ps, pd, pp, pv = out[-1]
            prev_end = ps + pd
            gap = s - prev_end
            if gap > max_gap:
                if filler:
                    added = filler(prev_end, gap, pp)
                    if added:
                        out.extend(added)
                    else:
                        out[-1] = (ps, pd + gap * 0.6, pp, pv)
                else:
                    out[-1] = (ps, min(pd + gap * 0.75, 8.0), pp, pv)
            out.append((s, d, p, v))
        return T.sort_notes(out)

    # ------------------------------------------------------------------
    @staticmethod
    def apply_template(notes: Sequence[Note], template_name: str, bpb=4.0,
                       start_beat=0.0) -> List[Note]:
        """
        Đặt lại thời điểm nốt theo khuôn nhịp của thể loại (giữ thứ tự cao độ).
        Dùng khi nhịp quá hỗn loạn - bảo đảm nhạc "có groove".
        """
        tmpl = RHYTHM_TEMPLATES.get(template_name, RHYTHM_TEMPLATES["pop_verse"])
        ordered = T.sort_notes(notes)
        if not ordered:
            return []
        out: List[Note] = []
        k = 0
        bar = 0
        total = T.notes_end(ordered)
        while k < len(ordered) and start_beat + bar * bpb <= total + bpb:
            base = start_beat + bar * bpb
            for (off, dur) in tmpl:
                if k >= len(ordered):
                    break
                _, _, p, v = ordered[k]
                out.append((base + off, dur, p, v))
                k += 1
            bar += 1
            if bar > 512:
                break
        return out

    # ------------------------------------------------------------------
    @staticmethod
    def swing(notes: Sequence[Note], amount=0.0, grid=0.5) -> List[Note]:
        if amount <= 0:
            return list(notes)
        out = []
        for (s, d, p, v) in notes:
            idx = s / grid
            if abs(idx - round(idx)) < 1e-6 and int(round(idx)) % 2 == 1:
                s += grid * T.clip(amount, 0.0, 0.6) * 0.5
            out.append((max(0.0, s), d, p, v))
        return T.sort_notes(out)

    # ------------------------------------------------------------------
    @staticmethod
    def humanize(notes: Sequence[Note], timing=0.012, velocity=5,
                 rng: Optional[random.Random] = None,
                 protect_downbeat=True, bpb=4.0) -> List[Note]:
        rng = rng or random.Random(0)
        out = []
        for (s, d, p, v) in notes:
            jt = 0.0 if (protect_downbeat and abs(s % bpb) < 1e-6) else \
                rng.uniform(-timing, timing)
            out.append((max(0.0, s + jt), d, p,
                        T.iclip(v + rng.randint(-velocity, velocity), 24, 127)))
        return T.sort_notes(out)

    # ------------------------------------------------------------------
    @staticmethod
    def phrase_align(notes: Sequence[Note], bpb=4.0, phrase_bars=2) -> List[Note]:
        """Dịch cả câu nhạc về đầu ô nhịp nếu lệch ít (giữ nguyên khoảng cách)."""
        if not notes:
            return []
        ordered = T.sort_notes(notes)
        first = ordered[0][0]
        unit = bpb * phrase_bars
        target = T.snap(first, unit)
        shift = target - first
        if abs(shift) > unit * 0.35:
            return ordered
        return [(max(0.0, s + shift), d, p, v) for (s, d, p, v) in ordered]

    # ------------------------------------------------------------------
    @staticmethod
    def metrics(notes: Sequence[Note], grid=0.25, bpb=4.0) -> Dict:
        """Chỉ số nhịp điệu cho QualityGate."""
        if len(notes) < 2:
            return {"grid_ratio": 0.0, "ioi_entropy": 0.0, "syncopation": 0.0,
                    "max_gap": 0.0, "overlap_ratio": 1.0, "n": len(notes)}
        ordered = T.sort_notes(notes)
        grid_ratio = T.on_grid_ratio(ordered, grid, tol=0.03)
        iois = [round((ordered[i][0] - ordered[i - 1][0]) / grid) * grid
                for i in range(1, len(ordered))]
        iois = [x for x in iois if x > 0]
        counts: Dict[float, int] = {}
        for x in iois:
            counts[x] = counts.get(x, 0) + 1
        tot = sum(counts.values()) or 1
        ent = -sum((c / tot) * math.log2(c / tot) for c in counts.values())
        norm_ent = ent / math.log2(max(2, len(counts))) if counts else 0.0
        sync = sum(1 for (s, _, _, _) in ordered
                   if T.beat_strength(s, bpb) <= 0.4) / len(ordered)
        overlaps = sum(1 for i in range(1, len(ordered))
                       if ordered[i][0] < ordered[i - 1][0] + ordered[i - 1][1] - 0.03)
        return {
            "grid_ratio": round(grid_ratio, 3),
            "ioi_entropy": round(norm_ent, 3),
            "ioi_kinds": len(counts),
            "syncopation": round(sync, 3),
            "max_gap": round(T.max_silence_gap(ordered), 3),
            "overlap_ratio": round(overlaps / max(1, len(ordered) - 1), 3),
            "n": len(ordered),
        }

    # ------------------------------------------------------------------
    @classmethod
    def clean_track(cls, notes: Sequence[Note], spec, polyphony=1,
                    grid: Optional[float] = None, quantize_strength=1.0,
                    max_dur: Optional[float] = None) -> List[Note]:
        """Pipeline làm sạch nhịp chuẩn cho 1 bè."""
        if not notes:
            return []
        g = grid if grid is not None else cls.adaptive_grid(spec)
        bpb = float(getattr(spec, "beats_per_bar", 4.0))
        out = cls.dedupe(notes)
        out = cls.quantize(out, g, strength=quantize_strength)
        out = cls.normalize_durations(out, g, max_dur=max_dur or bpb * 2,
                                      min_dur=max(0.125, g * 0.5))
        out = cls.resolve_overlaps(out, polyphony=polyphony)
        out = cls.close_gaps(out, max_gap=bpb * 1.5, grid=g)
        return out