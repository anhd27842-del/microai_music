"""
motif_dna.py - Trích xuất, nhân bản & biến tấu DNA chủ đề (v21.0).

Thuần Python (không cần numpy/torch/mido), tối ưu cho điện thoại/Termux.
  * Trích xuất DNA 4–8 nốt từ giai điệu chính (quãng tương đối, nhịp, contour, velocity).
  * Sinh biến tấu cho verse 2, bridge, chorus, outro: transpose, invert, retrograde,
    augment, diminish, sequence (đã sửa lỗi step=0 ở MotifEngine cũ), rhythm_shift.
  * Tùy chọn đối chiếu MotifMemoryStore để tránh trùng motif.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Set, Tuple

from . import theory as T
from .theory import Note


@dataclass
class MotifDNA:
    """Biểu diễn DNA gọn nhẹ của 1 motif giai điệu (4–8 nốt)."""
    intervals: List[int] = field(default_factory=list)     # bán cung so với nốt đầu
    durations: List[float] = field(default_factory=list)   # độ dài theo beat
    velocities: List[int] = field(default_factory=list)    # velocity tương ứng
    contour: List[int] = field(default_factory=list)       # -1, 0, +1 giữa các nốt liền kề
    root_pitch: int = 60
    offsets: List[float] = field(default_factory=list)     # onset tương đối so với nốt đầu
    fingerprint: str = ""

    @property
    def length(self) -> int:
        return len(self.intervals)

    @property
    def total_beats(self) -> float:
        if not self.durations:
            return 0.0
        if self.offsets and len(self.offsets) == len(self.durations):
            return max(o + d for o, d in zip(self.offsets, self.durations))
        return sum(self.durations)

    # ------------------------------------------------------------------
    @classmethod
    def extract(cls, notes: Sequence[Note], min_len: int = 4,
                max_len: int = 8) -> "MotifDNA":
        """Trích xuất DNA motif (4–8 nốt) từ giai điệu chính."""
        if not notes:
            return cls()
        ordered = T.sort_notes(notes)
        # Chọn đoạn 4–8 nốt có quãng rõ ràng (tránh đoạn toàn nốt lặp y hệt)
        chosen = ordered[:max_len]
        if len(ordered) > max_len:
            best_score = -1.0
            step = max(1, (len(ordered) - max_len) // 4)
            for i in range(0, len(ordered) - max_len + 1, step):
                win = ordered[i:i + max_len]
                unique_p = len({w[2] for w in win})
                span = max(w[2] for w in win) - min(w[2] for w in win)
                # Ưu tiên motif vừa đủ phong phú nhưng dễ hát (span <= 14)
                sc = unique_p * 2.0 - max(0, span - 14) * 0.5
                if sc > best_score:
                    best_score = sc
                    chosen = win
        if len(chosen) < min_len:
            chosen = ordered[:max(min_len, len(ordered))]

        t0 = chosen[0][0]
        p0 = chosen[0][2]
        intervals = [int(n[2] - p0) for n in chosen]
        durations = [round(max(0.125, float(n[1])), 4) for n in chosen]
        velocities = [T.iclip(n[3], 24, 127) for n in chosen]
        offsets = [round(max(0.0, float(n[0] - t0)), 4) for n in chosen]
        contour = [
            1 if intervals[i] > intervals[i - 1]
            else (-1 if intervals[i] < intervals[i - 1] else 0)
            for i in range(1, len(intervals))
        ]
        raw = "|".join(f"{iv:+d}:{d:.2f}" for iv, d in zip(intervals, durations))
        fp = hashlib.md5(raw.encode("utf-8")).hexdigest()[:12]
        return cls(
            intervals=intervals,
            durations=durations,
            velocities=velocities,
            contour=contour,
            root_pitch=int(p0),
            offsets=offsets,
            fingerprint=fp,
        )

    # ------------------------------------------------------------------
    @staticmethod
    def _snap_to_scale(pitch: int, scale_pcs: Optional[Set[int]],
                       low: int = 48, high: int = 84) -> int:
        p = int(pitch)
        while p < low:
            p += 12
        while p > high:
            p -= 12
        if not scale_pcs or (p % 12 in scale_pcs):
            return T.iclip(p, low, high)
        cands = [p + d for d in (-1, 1, -2, 2) if (p + d) % 12 in scale_pcs]
        if cands:
            return T.iclip(min(cands, key=lambda x: abs(x - p)), low, high)
        return T.iclip(p, low, high)

    def render(self, start_beat: float = 0.0, root_pitch: Optional[int] = None,
               variant: str = "original", scale_pcs: Optional[Set[int]] = None,
               max_beats: Optional[float] = None,
               velocity_scale: float = 1.0,
               low: int = 48, high: int = 84) -> List[Note]:
        """Sinh lại chuỗi nốt từ DNA theo kiểu biến tấu."""
        if not self.intervals:
            return []
        root = int(self.root_pitch if root_pitch is None else root_pitch)
        n = len(self.intervals)
        ivs = list(self.intervals)
        durs = list(self.durations)
        vels = list(self.velocities)

        if variant == "transpose_up":
            ivs = [x + 2 for x in ivs]
        elif variant == "transpose_down":
            ivs = [x - 2 for x in ivs]
        elif variant == "octave_up":
            ivs = [x + 12 for x in ivs]
        elif variant == "octave_down":
            ivs = [x - 12 for x in ivs]
        elif variant == "invert":
            ivs = [-x for x in ivs]
        elif variant == "retrograde":
            ivs = list(reversed(ivs))
            durs = list(reversed(durs))
            vels = list(reversed(vels))
        elif variant == "augment":
            durs = [min(4.0, round(d * 1.5, 4)) for d in durs]
        elif variant == "diminish":
            durs = [max(0.25, round(d * 0.5, 4)) for d in durs]
        elif variant == "sequence":
            # Dịch bậc tuyến tính (cứ nửa motif lên 2 bán cung)
            half = max(1, n // 2)
            ivs = [x + (i // half) * 2 for i, x in enumerate(ivs)]
        elif variant == "rhythm_shift":
            if len(durs) > 1:
                durs = durs[1:] + durs[:1]
        elif variant == "tail_flip":
            # Giữ đầu motif, đảo đuôi để câu nghe mới nhưng vẫn quen
            if n >= 4:
                ivs = ivs[:-2] + [-ivs[-2], -ivs[-1]]

        out: List[Note] = []
        t = float(start_beat)
        end_limit = (start_beat + max_beats) if max_beats is not None else None
        for iv, d, v in zip(ivs, durs, vels):
            if end_limit is not None and t >= end_limit - 1e-6:
                break
            dur = d if end_limit is None else min(d, max(0.125, end_limit - t))
            pitch = self._snap_to_scale(root + iv, scale_pcs, low=low, high=high)
            vel = T.iclip(v * velocity_scale, 28, 127)
            out.append((round(t, 4), round(dur, 4), pitch, vel))
            t += dur
        return out

    # ------------------------------------------------------------------
    def variations_for_section(self, section_name: str,
                               start_beat: float = 0.0,
                               root_pitch: Optional[int] = None,
                               scale_pcs: Optional[Set[int]] = None,
                               max_beats: Optional[float] = None,
                               occurrence: int = 0) -> List[Note]:
        """Chọn kiểu biến tấu hợp lý theo tên section."""
        sec = (section_name or "verse").lower()
        table = {
            "intro":     ["augment", "original"],
            "verse":     ["original", "tail_flip", "rhythm_shift"],
            "build":     ["diminish", "sequence"],
            "chorus":    ["transpose_up", "sequence", "octave_up"],
            "drop":      ["diminish", "octave_up"],
            "bridge":    ["invert", "retrograde"],
            "break":     ["augment", "invert"],
            "variation": ["sequence", "tail_flip", "invert"],
            "coda":      ["augment", "transpose_down"],
            "outro":     ["augment", "retrograde"],
        }
        choices = table.get(sec, ["original", "tail_flip"])
        variant = choices[occurrence % len(choices)]
        return self.render(
            start_beat=start_beat,
            root_pitch=root_pitch,
            variant=variant,
            scale_pcs=scale_pcs,
            max_beats=max_beats,
        )

    def similarity(self, other: "MotifDNA") -> float:
        """Độ tương đồng contour (0..1) với 1 MotifDNA khác."""
        m = min(len(self.contour), len(other.contour))
        if m == 0:
            return 0.0
        return round(sum(1 for i in range(m) if self.contour[i] == other.contour[i]) / m, 3)

    def ensure_novel_with_store(self, store, root_pitch: Optional[int] = None,
                                scale_pcs: Optional[Set[int]] = None,
                                threshold: float = 0.85) -> Tuple[List[Note], str]:
        """Đối chiếu MotifMemoryStore; nếu trùng thì thử lần lượt các biến tấu."""
        candidates = ["original", "invert", "retrograde", "tail_flip",
                      "transpose_up", "sequence", "rhythm_shift"]
        best_variant = "original"
        best_notes = self.render(root_pitch=root_pitch, variant="original", scale_pcs=scale_pcs)
        best_sim = 1.0
        for vname in candidates:
            notes = self.render(root_pitch=root_pitch, variant=vname, scale_pcs=scale_pcs)
            if not store:
                return notes, vname
            is_dup, sim = store.check_duplicate(notes, threshold=threshold)
            if not is_dup:
                return notes, vname
            if sim < best_sim:
                best_sim = sim
                best_variant = vname
                best_notes = notes
        return best_notes, best_variant

    def to_dict(self) -> Dict:
        return {
            "intervals": self.intervals,
            "durations": self.durations,
            "velocities": self.velocities,
            "contour": self.contour,
            "root_pitch": self.root_pitch,
            "offsets": self.offsets,
            "fingerprint": self.fingerprint,
        }
