"""
melody_shaper.py - LỚP CHỐNG GIAI ĐIỆU NHẠT / NHẢY LOẠN / LẶP MÁY.

Bản cũ chỉ "kẹp" bước nhảy lớn (fix_outlier_jumps) - làm giai điệu bị bẻ
nhưng không tạo hình dáng câu nhạc, không có kết câu, không phát triển motif.

Lớp mới tạo giai điệu có HƠI THỞ và CÓ CHỦ ĐÍCH:
  1. Đưa về âm vực nhạc cụ + thang âm (giữ nốt màu có kiểm soát).
  2. Cân bằng bước tiến (step) / nhảy (leap) + luật "nhảy xong phải bước lại".
  3. Phá đơn điệu: nốt lặp liền kề, dao động A-B-A-B, đường thẳng đều.
  4. Vòm câu nhạc (phrase arch): mỗi câu có đỉnh cao trào rồi hạ xuống.
  5. Kết câu (cadence) về nốt hợp âm; kết bài về nốt chủ (tonic).
  6. Phát triển motif A→A'→B (transpose/invert/retrograde/augment) thay vì
     lặp nguyên xi hoặc sinh mới hoàn toàn.
  7. Lấp khoảng lặng bằng nốt đi nối (passing/neighbor tone) đúng thang âm.
  8. Sinh bè đối (counter-melody) chuyển động ngược chiều ở cao trào.
"""
from __future__ import annotations

import random
from typing import Dict, List, Optional, Sequence, Tuple

from . import theory as T
from .constants import INSTRUMENT_RANGE, SECTION_RHYTHM
from .theory import Note


class MelodyShaper:
    # ------------------------------------------------------------------
    @staticmethod
    def tessitura(spec) -> Tuple[int, int]:
        inst = getattr(spec, "instrument", "piano")
        low, high = INSTRUMENT_RANGE.get(inst, (36, 96))
        # giai điệu nên nằm nửa trên âm vực nhạc cụ
        return (max(low, 52 if inst != "bass" else low), min(high, 88))

    # ------------------------------------------------------------------
    @classmethod
    def to_scale_and_range(cls, melody: Sequence[Note], spec,
                           root: Optional[int] = None,
                           scale_type: Optional[str] = None) -> Tuple[List[Note], int]:
        root = int(root if root is not None else getattr(spec, "root_pitch", 60))
        scale_type = scale_type or getattr(spec, "scale_type", "major")
        low, high = cls.tessitura(spec)
        fixed = 0
        out: List[Note] = []
        for (s, d, p, v) in melody:
            np_ = p
            if np_ < low or np_ > high:
                while np_ < low:
                    np_ += 12
                while np_ > high:
                    np_ -= 12
            if not T.in_scale(np_, root, scale_type):
                np_ = T.nearest_scale_pitch(np_, root, scale_type, low, high)
            np_ = T.iclip(np_, low, high)
            if np_ != p:
                fixed += 1
            out.append((s, d, np_, v))
        return out, fixed

    # ------------------------------------------------------------------
    @classmethod
    def balance_motion(cls, melody: Sequence[Note], spec, root=None,
                       scale_type=None, max_leap=None) -> Tuple[List[Note], Dict]:
        """
        Luật hoà âm cổ điển:
          - nhảy > quãng 5 (>7 nửa cung) thì nốt sau phải đi ngược lại bằng bước tiến
          - không nhảy 2 lần liên tiếp cùng chiều
          - không dao động 2 cao độ quá 4 lần
        """
        if len(melody) < 3:
            return list(melody), {"leaps_fixed": 0, "oscillation_fixed": 0}
        root = int(root if root is not None else getattr(spec, "root_pitch", 60))
        scale_type = scale_type or getattr(spec, "scale_type", "major")
        max_leap = int(max_leap or getattr(spec, "max_leap", 9))
        low, high = cls.tessitura(spec)
        out = list(melody)
        leaps_fixed = osc_fixed = 0
        for i in range(1, len(out)):
            s, d, p, v = out[i]
            prev = out[i - 1][2]
            prev2 = out[i - 2][2] if i >= 2 else prev
            iv = p - prev
            new_p = p
            if abs(iv) > max_leap:
                direction = 1 if iv > 0 else -1
                new_p = T.nearest_scale_pitch(prev + direction * max_leap, root,
                                              scale_type, low, high)
                leaps_fixed += 1
            elif abs(iv) > 5 and i + 1 < len(out):
                # nhảy quãng 4/5: nốt sau nên bước ngược lại
                ns, nd, np2, nv = out[i + 1]
                if (np2 - new_p) * iv > 0 and abs(np2 - new_p) > 2:
                    step_dir = -1 if iv > 0 else 1
                    cand = T.nearest_scale_pitch(new_p + step_dir * 2, root,
                                                 scale_type, low, high)
                    out[i + 1] = (ns, nd, cand, nv)
                    leaps_fixed += 1
            # hai nhảy liên tiếp cùng chiều → hạ nhảy thứ hai
            if i >= 2 and (new_p - prev) * (prev - prev2) > 0 \
                    and abs(new_p - prev) > 4 and abs(prev - prev2) > 4:
                new_p = T.nearest_scale_pitch(prev + (2 if new_p > prev else -2),
                                              root, scale_type, low, high)
                leaps_fixed += 1
            # dao động A-B-A-B
            if i >= 3 and out[i - 1][2] == out[i - 3][2] and new_p == prev2 \
                    and new_p != prev:
                new_p = T.nearest_scale_pitch(prev + (3 if new_p >= prev else -3),
                                              root, scale_type, low, high)
                osc_fixed += 1
            out[i] = (s, d, T.iclip(new_p, low, high), v)
        return out, {"leaps_fixed": leaps_fixed, "oscillation_fixed": osc_fixed}

    # ------------------------------------------------------------------
    @classmethod
    def break_monotony(cls, melody: Sequence[Note], spec, root=None,
                       scale_type=None, max_run=3) -> Tuple[List[Note], int]:
        """Phá chuỗi nốt đứng yên / đường thẳng đều bằng nốt lân cận trong thang âm."""
        if len(melody) < 4:
            return list(melody), 0
        root = int(root if root is not None else getattr(spec, "root_pitch", 60))
        scale_type = scale_type or getattr(spec, "scale_type", "major")
        low, high = cls.tessitura(spec)
        out = list(melody)
        changed = 0
        run = 1
        for i in range(1, len(out)):
            if out[i][2] == out[i - 1][2]:
                run += 1
            else:
                run = 1
            if run > max_run:
                s, d, p, v = out[i]
                step = 2 if (i % 2 == 0) else -2
                cand = T.nearest_scale_pitch(p + step, root, scale_type, low, high)
                if cand == p:
                    cand = T.nearest_scale_pitch(p - step, root, scale_type, low, high)
                out[i] = (s, d, cand, v)
                changed += 1
                run = 1
        return out, changed

    # ------------------------------------------------------------------
    @classmethod
    def shape_phrases(cls, melody: Sequence[Note], spec, phrase_bars=2,
                      root=None, scale_type=None) -> Tuple[List[Note], Dict]:
        """
        Vòm câu nhạc: trong mỗi câu (phrase_bars ô nhịp) bảo đảm
          - có 1 đỉnh cao nhất nằm khoảng 40-80% câu
          - nốt cuối câu không cao hơn đỉnh (hạ nhiệt)
          - có nghỉ thở ngắn cuối câu
        """
        if len(melody) < 6:
            return list(melody), {"phrases": 0, "arched": 0}
        root = int(root if root is not None else getattr(spec, "root_pitch", 60))
        scale_type = scale_type or getattr(spec, "scale_type", "major")
        bpb = float(getattr(spec, "beats_per_bar", 4.0))
        plen = bpb * phrase_bars
        low, high = cls.tessitura(spec)
        ordered = T.sort_notes(melody)
        groups: Dict[int, List[int]] = {}
        for i, (s, _, _, _) in enumerate(ordered):
            groups.setdefault(int(s // plen), []).append(i)
        out = list(ordered)
        arched = 0
        for _, idxs in sorted(groups.items()):
            if len(idxs) < 4:
                continue
            pitches = [out[i][2] for i in idxs]
            peak_pos = max(range(len(idxs)), key=lambda k: pitches[k])
            frac = peak_pos / max(1, len(idxs) - 1)
            if not (0.30 <= frac <= 0.85):
                target = idxs[int(len(idxs) * 0.6)]
                s, d, p, v = out[target]
                cand = T.nearest_scale_pitch(max(pitches) + 2, root, scale_type,
                                             low, high)
                out[target] = (s, d, cand, min(127, v + 6))
                arched += 1
            # hạ nốt cuối câu nếu đang là đỉnh
            last_i = idxs[-1]
            ls, ld, lp, lv = out[last_i]
            if lp >= max(pitches) and len(idxs) >= 5:
                cand = T.nearest_scale_pitch(lp - 3, root, scale_type, low, high)
                out[last_i] = (ls, ld * 0.8, cand, int(lv * 0.9))
                arched += 1
            else:
                out[last_i] = (ls, ld * 0.85, lp, int(lv * 0.94))
        return T.sort_notes(out), {"phrases": len(groups), "arched": arched}

    # ------------------------------------------------------------------
    @classmethod
    def cadence(cls, melody: Sequence[Note], harmony, spec,
                final_tonic=True) -> Tuple[List[Note], int]:
        """Kết câu về nốt hợp âm; kết bài về nốt chủ (tonic) ở quãng ổn định."""
        if not melody or harmony is None or not harmony.events:
            return list(melody), 0
        ordered = T.sort_notes(melody)
        low, high = cls.tessitura(spec)
        bpb = float(getattr(spec, "beats_per_bar", 4.0))
        fixed = 0
        out = list(ordered)
        # cuối mỗi 4 bar: về nốt hợp âm
        for i, (s, d, p, v) in enumerate(out):
            bar_pos = s % (bpb * 4)
            is_phrase_end = bar_pos >= bpb * 3.5
            if not is_phrase_end:
                continue
            ev = harmony.chord_at(s)
            if not ev:
                continue
            if T.consonance(p, ev.pitches, harmony.root, harmony.scale_type, True) < 0.9:
                cand = T.nearest_consonant_pitch(p, ev.pitches, harmony.root,
                                                 harmony.scale_type, low, high, 3)
                out[i] = (s, d, cand, v)
                fixed += 1
        if final_tonic and out:
            s, d, p, v = out[-1]
            tonic = harmony.root
            while tonic < low:
                tonic += 12
            while tonic > high:
                tonic -= 12
            if abs(tonic - p) <= 7:
                out[-1] = (s, max(d, 1.5), T.iclip(tonic, low, high), max(v, 80))
                fixed += 1
        return out, fixed

    # ------------------------------------------------------------------
    @classmethod
    def gap_filler(cls, spec, root=None, scale_type=None):
        """Trả về hàm điền nốt đi nối cho RhythmEngine.close_gaps."""
        root = int(root if root is not None else getattr(spec, "root_pitch", 60))
        scale_type = scale_type or getattr(spec, "scale_type", "major")
        low, high = cls.tessitura(spec)
        grid = 0.5

        def fill(start: float, length: float, last_pitch: int) -> List[Note]:
            if length < grid * 1.5:
                return []
            steps = int(length / grid)
            out: List[Note] = []
            p = last_pitch
            direction = 1 if (int(start) % 2 == 0) else -1
            for k in range(steps):
                p = T.nearest_scale_pitch(p + direction * 2, root, scale_type,
                                          low, high)
                if p == last_pitch:
                    direction *= -1
                out.append((start + k * grid, grid * 0.9, p, 72))
                last_pitch = p
            return out

        return fill

    # ------------------------------------------------------------------
    @staticmethod
    def extract_motif(melody: Sequence[Note], root: int, n=8) -> List[Tuple[int, float]]:
        ordered = T.sort_notes(melody)
        return [(p - root, round(d, 3)) for (_, d, p, _) in ordered[:n]]

    # ------------------------------------------------------------------
    @classmethod
    def develop_motif(cls, motif: Sequence[Tuple[int, float]], kind: str,
                      root: int, scale_type: str, start_beat: float,
                      velocity=88, low=52, high=88) -> List[Note]:
        """Biến tấu motif có kiểm soát (thay MotifEngine bản cũ thiếu snapping)."""
        if not motif:
            return []
        seq = list(motif)
        if kind == "retrograde":
            seq = list(reversed(seq))
        elif kind == "invert":
            seq = [(-off, d) for (off, d) in seq]
        elif kind == "augment":
            seq = [(off, d * 1.5) for (off, d) in seq]
        elif kind == "diminish":
            seq = [(off, max(0.25, d * 0.5)) for (off, d) in seq]
        elif kind == "transpose_up":
            seq = [(off + 7, d) for (off, d) in seq]
        elif kind == "transpose_down":
            seq = [(off - 5, d) for (off, d) in seq]
        elif kind == "sequence":
            seq = [(off + (2 if i >= len(motif) // 2 else 0), d)
                   for i, (off, d) in enumerate(seq)]
        out: List[Note] = []
        t = start_beat
        for (off, d) in seq:
            p = T.nearest_scale_pitch(root + off, root, scale_type, low, high)
            out.append((t, max(0.25, d), p, velocity))
            t += max(0.25, d)
        return out

    # ------------------------------------------------------------------
    @classmethod
    def counter_melody(cls, melody: Sequence[Note], harmony, spec,
                       spans=None) -> List[Note]:
        """
        Bè đối: đi ngược chiều giai điệu, chủ yếu quãng 3/6 dưới,
        chỉ xuất hiện ở section cho phép (chorus/drop/bridge/break).
        """
        from .constants import SECTION_TEXTURE
        if len(melody) < 8 or harmony is None:
            return []
        ordered = T.sort_notes(melody)
        out: List[Note] = []
        for i in range(1, len(ordered), 2):
            s, d, p, v = ordered[i]
            span_name = "verse"
            if spans:
                for sp in spans:
                    if sp.contains(s):
                        span_name = sp.name
                        break
            if not SECTION_TEXTURE.get(span_name, {}).get("counter", False):
                continue
            ev = harmony.chord_at(s)
            chord = ev.pitches if ev else []
            prev_dir = ordered[i][2] - ordered[i - 1][2]
            want = p - (4 if prev_dir >= 0 else -3)  # ngược chiều
            cand = T.nearest_consonant_pitch(want, chord, harmony.root,
                                             harmony.scale_type,
                                             low=40, high=76, max_dist=4)
            if abs(cand - p) < 2:
                continue
            out.append((s, max(0.5, d * 1.2), cand, int(v * 0.62)))
        return out

    # ------------------------------------------------------------------
    @classmethod
    def shape(cls, melody: Sequence[Note], spec, harmony=None, spans=None,
              rng: Optional[random.Random] = None) -> Tuple[List[Note], Dict]:
        """Pipeline định hình giai điệu đầy đủ (gọi từ RepairEngine/pipeline)."""
        report: Dict = {}
        if not melody:
            return [], report
        root = harmony.root if harmony else getattr(spec, "root_pitch", 60)
        scale = harmony.scale_type if harmony else getattr(spec, "scale_type", "major")
        out, n = cls.to_scale_and_range(melody, spec, root, scale)
        report["scale_range_fixed"] = n
        out, r = cls.balance_motion(out, spec, root, scale)
        report.update(r)
        out, n = cls.break_monotony(out, spec, root, scale)
        report["monotony_fixed"] = n
        out, r = cls.shape_phrases(out, spec, 2, root, scale)
        report.update(r)
        if harmony:
            out, n = cls.cadence(out, harmony, spec)
            report["cadence_fixed"] = n
        report["contour_after"] = T.contour(out, 24)
        report["leap_ratio_after"] = round(T.leap_ratio(out), 3)
        report["step_ratio_after"] = round(T.step_ratio(out), 3)
        report["range_after"] = T.pitch_range(out)
        return out, report