"""
mix_assistant.py - Tự động cân bằng âm lượng, stereo pan & fade (v21.0).

Thuần Python (không cần mixer ngoài):
  * Cân velocity giữa Melody / VocalGuide / Counter / Comp / Bass / Arp / Pad / Drums.
  * Tự động thêm CC7 (Volume) cho từng track.
  * Tự động thêm CC10 (Pan) để tạo không gian stereo sạch, dễ nghe trên tai nghe/loa điện thoại.
  * Tự động tạo fade-in nhẹ ở intro và fade-out êm ở outro qua CC7 & velocity taper.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from . import theory as T
from .theory import Note


# Bảng preset mix theo tên track (lowercase)
# volume: CC7 (0..127), pan: CC10 (0=trái, 64=giữa, 127=phải), vel_mult/cap
MIX_PRESETS: Dict[str, Dict] = {
    "melody":     {"volume": 112, "pan": 64, "vel_mult": 1.05, "vel_min": 52, "vel_max": 122},
    "vocalguide": {"volume": 100, "pan": 64, "vel_mult": 0.95, "vel_min": 48, "vel_max": 112},
    "counter":    {"volume": 82,  "pan": 46, "vel_mult": 0.85, "vel_min": 36, "vel_max": 100},
    "comp":       {"volume": 84,  "pan": 42, "vel_mult": 0.86, "vel_min": 32, "vel_max": 98},
    "bass":       {"volume": 102, "pan": 64, "vel_mult": 0.98, "vel_min": 48, "vel_max": 114},
    "arp":        {"volume": 72,  "pan": 88, "vel_mult": 0.78, "vel_min": 28, "vel_max": 88},
    "pad":        {"volume": 64,  "pan": 78, "vel_mult": 0.72, "vel_min": 24, "vel_max": 76},
    "drums":      {"volume": 96,  "pan": 64, "vel_mult": 0.92, "vel_min": 30, "vel_max": 116},
}

DEFAULT_PRESET = {"volume": 86, "pan": 64, "vel_mult": 0.90, "vel_min": 30, "vel_max": 108}


class MixAssistant:
    """Cân bằng velocity, thêm CC7 volume, CC10 pan và intro/outro fade cho list Track."""

    @staticmethod
    def preset_for(track) -> Dict:
        name = (getattr(track, "name", "") or "").strip().lower()
        if getattr(track, "is_drum", False):
            return MIX_PRESETS["drums"]
        return MIX_PRESETS.get(name, DEFAULT_PRESET)

    @classmethod
    def apply(cls, tracks: List, structure=None,
              fade_in_beats: float = 2.0,
              fade_out_beats: float = 4.0,
              add_cc: bool = True) -> List:
        """Cân bằng toàn bộ tracks tại chỗ (in-place) và trả về tracks."""
        if not tracks:
            return tracks

        total_end = max((getattr(t, "end_beat", 0.0) for t in tracks), default=0.0)
        fi = max(0.0, float(fade_in_beats))
        fo = max(0.0, float(fade_out_beats))
        if total_end > 0 and fo > total_end * 0.25:
            fo = total_end * 0.20
        if total_end > 0 and fi > total_end * 0.15:
            fi = total_end * 0.10

        for tr in tracks:
            preset = cls.preset_for(tr)
            vel_mult = preset["vel_mult"]
            vel_min = preset["vel_min"]
            vel_max = preset["vel_max"]

            # 1. Cân velocity + fade nhẹ đầu/cuối
            balanced: List[Note] = []
            for (s, d, p, v) in tr.notes:
                fade = 1.0
                if fi > 0 and s < fi:
                    fade *= 0.65 + 0.35 * (s / fi)
                if fo > 0 and total_end > fo and s > total_end - fo:
                    remain = max(0.0, (total_end - s) / fo)
                    fade *= 0.45 + 0.55 * remain
                nv = T.iclip(v * vel_mult * fade, vel_min, vel_max)
                balanced.append((s, d, p, nv))
            tr.notes = balanced

            # 2. CC7 (Volume) & CC10 (Pan)
            if add_cc:
                base_vol = preset["volume"]
                pan = preset["pan"]
                cc: List[Tuple[float, int, int]] = [
                    (0.0, 10, T.iclip(pan, 0, 127)),
                ]
                if fi > 0.25:
                    cc.append((0.0, 7, T.iclip(base_vol * 0.65, 20, 127)))
                    cc.append((round(fi, 3), 7, T.iclip(base_vol, 20, 127)))
                else:
                    cc.append((0.0, 7, T.iclip(base_vol, 20, 127)))

                if fo > 0.5 and total_end > fo + 0.5:
                    cc.append((round(total_end - fo, 3), 7, T.iclip(base_vol, 20, 127)))
                    cc.append((round(total_end, 3), 7, T.iclip(base_vol * 0.38, 12, 127)))

                # Giữ lại CC hiện có (sustain CC64, expression CC11...) nhưng bỏ trùng CC7/CC10 ở t=0
                existing = [c for c in getattr(tr, "cc", []) if c[1] not in (7, 10)]
                tr.cc = sorted(existing + cc, key=lambda c: c[0])

        return tracks

    @classmethod
    def report(cls, tracks: List) -> List[Dict]:
        """Tóm tắt mix ngắn gọn để hiển thị CLI/Explain-Why."""
        rows = []
        for tr in tracks:
            p = cls.preset_for(tr)
            avg_vel = (sum(n[3] for n in tr.notes) / len(tr.notes)) if tr.notes else 0.0
            cc_list = getattr(tr, "cc", []) or []
            cc7_vals = [int(v) for (_, c, v) in cc_list if c == 7]
            cc7 = max(cc7_vals) if cc7_vals else None
            cc10 = next((int(v) for (_, c, v) in cc_list if c == 10), None)
            rows.append({
                "track": getattr(tr, "name", "?"),
                "channel": getattr(tr, "channel", 0),
                "volume_cc7": p["volume"] if cc7 is None else cc7,
                "pan_cc10": p["pan"] if cc10 is None else cc10,
                "avg_vel": round(avg_vel, 1),
                "notes": len(tr.notes),
            })
        return rows
