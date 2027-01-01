"""
groove_library.py - Thư viện nhịp điệu (Groove Template Library, v21.0).

Thuần Python, cung cấp 16 template groove sẵn dùng:
  pop_straight, pop_bounce, swing_jazz, shuffle_blues, half_time, trap,
  bossa_nova, waltz_3_4, rock_drive, edm_four_on_floor, lofi_chill,
  ballad_gentle, reggae_skank, funk_sync, afrobeat, latin_son

Mỗi template phủ pattern lên trống + bass + comp mà không cần train lại model.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

from . import theory as T
from .constants import GM_DRUMS
from .theory import Note


GROOVE_TEMPLATES: Dict[str, Dict] = {
    "pop_straight": {
        "bpb": 4.0, "swing": 0.0, "comp_mode": "sustain",
        "kick": [0.0, 2.0], "snare": [1.0, 3.0],
        "hat_step": 0.5, "open_hat": [3.5],
        "bass_offsets": [(0.0, 1.5), (2.0, 1.5)],
        "comp_offsets": [(0.0, 1.9), (2.0, 1.9)],
    },
    "pop_bounce": {
        "bpb": 4.0, "swing": 0.08, "comp_mode": "stab",
        "kick": [0.0, 1.5, 2.0, 3.5], "snare": [1.0, 3.0],
        "hat_step": 0.25, "open_hat": [3.5],
        "bass_offsets": [(0.0, 0.75), (1.5, 0.5), (2.0, 0.75), (3.5, 0.45)],
        "comp_offsets": [(0.0, 0.4), (0.75, 0.35), (1.5, 0.35), (2.5, 0.35), (3.25, 0.35)],
    },
    "swing_jazz": {
        "bpb": 4.0, "swing": 0.30, "comp_mode": "stab",
        "kick": [0.0, 2.5], "snare": [1.0, 3.0],
        "hat_step": 0.5, "open_hat": [1.5, 3.5],
        "bass_offsets": [(0.0, 0.95), (1.0, 0.95), (2.0, 0.95), (3.0, 0.95)],
        "comp_offsets": [(0.0, 0.4), (1.5, 0.4), (2.5, 0.5)],
    },
    "shuffle_blues": {
        "bpb": 4.0, "swing": 0.28, "comp_mode": "pulse",
        "kick": [0.0, 1.66, 2.0, 3.66], "snare": [1.0, 3.0],
        "hat_step": 0.5, "open_hat": [3.5],
        "bass_offsets": [(0.0, 0.65), (1.0, 0.65), (2.0, 0.65), (3.0, 0.65)],
        "comp_offsets": [(0.0, 0.5), (1.0, 0.5), (2.0, 0.5), (3.0, 0.5)],
    },
    "half_time": {
        "bpb": 4.0, "swing": 0.0, "comp_mode": "sustain",
        "kick": [0.0, 2.5], "snare": [2.0],
        "hat_step": 0.5, "open_hat": [3.5],
        "bass_offsets": [(0.0, 2.0), (2.5, 1.4)],
        "comp_offsets": [(0.0, 3.8)],
    },
    "trap": {
        "bpb": 4.0, "swing": 0.0, "comp_mode": "pulse",
        "kick": [0.0, 1.75, 2.5], "snare": [2.0],
        "hat_step": 0.25, "open_hat": [1.5, 3.5],
        "bass_offsets": [(0.0, 1.5), (1.75, 0.7), (2.5, 1.2)],
        "comp_offsets": [(0.0, 1.0), (2.0, 1.0)],
    },
    "bossa_nova": {
        "bpb": 4.0, "swing": 0.0, "comp_mode": "stab",
        "kick": [0.0, 1.5, 2.0, 3.5], "snare": [0.0, 1.5, 3.0],
        "hat_step": 0.5, "open_hat": [],
        "bass_offsets": [(0.0, 1.4), (1.5, 0.45), (2.0, 1.4), (3.5, 0.45)],
        "comp_offsets": [(0.0, 0.45), (1.5, 0.45), (2.5, 0.45), (3.5, 0.4)],
    },
    "waltz_3_4": {
        "bpb": 3.0, "swing": 0.0, "comp_mode": "pulse",
        "kick": [0.0], "snare": [1.0, 2.0],
        "hat_step": 0.5, "open_hat": [],
        "bass_offsets": [(0.0, 0.95), (1.0, 0.4), (2.0, 0.4)],
        "comp_offsets": [(1.0, 0.5), (2.0, 0.5)],
    },
    "rock_drive": {
        "bpb": 4.0, "swing": 0.0, "comp_mode": "pulse",
        "kick": [0.0, 0.5, 2.0, 2.5], "snare": [1.0, 3.0],
        "hat_step": 0.5, "open_hat": [3.5],
        "bass_offsets": [(0.0, 0.45), (0.5, 0.45), (1.0, 0.45), (1.5, 0.45),
                         (2.0, 0.45), (2.5, 0.45), (3.0, 0.45), (3.5, 0.45)],
        "comp_offsets": [(0.0, 0.45), (1.0, 0.45), (2.0, 0.45), (3.0, 0.45)],
    },
    "edm_four_on_floor": {
        "bpb": 4.0, "swing": 0.0, "comp_mode": "stab",
        "kick": [0.0, 1.0, 2.0, 3.0], "snare": [1.0, 3.0],
        "hat_step": 0.25, "open_hat": [0.5, 1.5, 2.5, 3.5],
        "bass_offsets": [(0.5, 0.45), (1.5, 0.45), (2.5, 0.45), (3.5, 0.45)],
        "comp_offsets": [(0.0, 0.35), (0.75, 0.35), (1.5, 0.35), (2.5, 0.35), (3.25, 0.35)],
    },
    "lofi_chill": {
        "bpb": 4.0, "swing": 0.22, "comp_mode": "sustain",
        "kick": [0.0, 2.25], "snare": [1.0, 3.0],
        "hat_step": 0.5, "open_hat": [3.5],
        "bass_offsets": [(0.0, 1.8), (2.25, 1.5)],
        "comp_offsets": [(0.0, 3.6)],
    },
    "ballad_gentle": {
        "bpb": 4.0, "swing": 0.0, "comp_mode": "sustain",
        "kick": [0.0, 2.0], "snare": [3.0],
        "hat_step": 1.0, "open_hat": [],
        "bass_offsets": [(0.0, 1.9), (2.0, 1.9)],
        "comp_offsets": [(0.0, 3.85)],
    },
    "reggae_skank": {
        "bpb": 4.0, "swing": 0.12, "comp_mode": "stab",
        "kick": [2.0], "snare": [2.0],
        "hat_step": 0.5, "open_hat": [1.5, 3.5],
        "bass_offsets": [(0.0, 0.8), (1.5, 0.45), (2.0, 0.8), (3.0, 0.8)],
        "comp_offsets": [(0.5, 0.28), (1.5, 0.28), (2.5, 0.28), (3.5, 0.28)],
    },
    "funk_sync": {
        "bpb": 4.0, "swing": 0.06, "comp_mode": "stab",
        "kick": [0.0, 0.75, 2.0, 2.75], "snare": [1.0, 3.0],
        "hat_step": 0.25, "open_hat": [1.75, 3.75],
        "bass_offsets": [(0.0, 0.4), (0.75, 0.4), (1.5, 0.4), (2.0, 0.4), (2.75, 0.4), (3.5, 0.4)],
        "comp_offsets": [(0.0, 0.25), (0.75, 0.25), (1.75, 0.25), (2.5, 0.25), (3.25, 0.25)],
    },
    "afrobeat": {
        "bpb": 4.0, "swing": 0.05, "comp_mode": "stab",
        "kick": [0.0, 1.5, 2.5], "snare": [1.0, 2.75, 3.5],
        "hat_step": 0.25, "open_hat": [0.75, 2.25],
        "bass_offsets": [(0.0, 0.7), (1.5, 0.7), (2.5, 0.7), (3.5, 0.4)],
        "comp_offsets": [(0.0, 0.35), (1.25, 0.35), (2.5, 0.35), (3.25, 0.35)],
    },
    "latin_son": {
        "bpb": 4.0, "swing": 0.0, "comp_mode": "stab",
        "kick": [0.0, 1.5, 3.0], "snare": [1.0, 2.5, 3.5],
        "hat_step": 0.5, "open_hat": [1.5],
        "bass_offsets": [(0.0, 1.4), (1.5, 1.4), (3.0, 0.9)],
        "comp_offsets": [(0.0, 0.4), (1.0, 0.4), (1.5, 0.4), (2.5, 0.4), (3.5, 0.4)],
    },
}


class GrooveLibrary:
    """Quản lý & áp dụng template groove lên trống, bass, comp."""

    @staticmethod
    def list_templates() -> List[str]:
        return sorted(GROOVE_TEMPLATES.keys())

    @staticmethod
    def get(name: str) -> Dict:
        key = (name or "").strip().lower().replace("-", "_").replace(" ", "_")
        return GROOVE_TEMPLATES.get(key, GROOVE_TEMPLATES["pop_straight"])

    @staticmethod
    def auto_pick(spec) -> str:
        """Tự chọn groove phù hợp dựa trên spec (nếu người dùng không chỉ định)."""
        explicit = (getattr(spec, "groove", "") or "").strip()
        if explicit and explicit.lower() in GROOVE_TEMPLATES:
            return explicit.lower()
        idea = (getattr(spec, "idea", "") or "").lower()
        style = (getattr(spec, "structure", "pop") or "pop").lower()
        mood = (getattr(spec, "mood", "") or "").lower()
        swing = float(getattr(spec, "swing", 0.0) or 0.0)
        energy = float(getattr(spec, "energy", 0.5) or 0.5)
        bpb = float(getattr(spec, "beats_per_bar", 4.0) or 4.0)

        if abs(bpb - 3.0) < 0.1 or "waltz" in idea:
            return "waltz_3_4"
        for kw, tmpl in (
            ("trap", "trap"),
            ("bossa", "bossa_nova"),
            ("reggae", "reggae_skank"),
            ("funk", "funk_sync"),
            ("afro", "afrobeat"),
            ("latin", "latin_son"),
            ("shuffle", "shuffle_blues"),
            ("blues", "shuffle_blues"),
            ("half-time", "half_time"),
            ("halftime", "half_time"),
            ("lofi", "lofi_chill"),
            ("rock", "rock_drive"),
            ("jazz", "swing_jazz"),
            ("swing", "swing_jazz"),
        ):
            if kw in idea or kw in mood:
                return tmpl
        if style == "edm":
            return "edm_four_on_floor"
        if style == "ballad":
            return "lofi_chill" if "chill" in mood else "ballad_gentle"
        if swing >= 0.2:
            return "swing_jazz"
        if energy >= 0.72:
            return "pop_bounce"
        return "pop_straight"

    # ------------------------------------------------------------------
    @classmethod
    def render_drum_bar(cls, template_name: str, bar_start: float,
                        bpb: float = 4.0, heavy: bool = False,
                        bar_idx: int = 0) -> List[Note]:
        """Sinh 1 bar trống theo template."""
        tmpl = cls.get(template_name)
        K, S, H, OH = (
            GM_DRUMS["kick"], GM_DRUMS["snare"],
            GM_DRUMS["hat_closed"], GM_DRUMS["hat_open"],
        )
        out: List[Note] = []
        for off in tmpl["kick"]:
            if off < bpb - 1e-6:
                out.append((bar_start + off, 0.25, K, 108 if heavy else 94))
        for off in tmpl["snare"]:
            if off < bpb - 1e-6:
                out.append((bar_start + off, 0.25, S, 96 if heavy else 82))

        step = max(0.25, float(tmpl.get("hat_step", 0.5)))
        if heavy and step > 0.25:
            step = 0.25
        open_set = [float(x) for x in tmpl.get("open_hat", [])]
        k = 0
        while k * step < bpb - 1e-6:
            off = round(k * step, 4)
            is_open = heavy and any(abs(off - o) < 0.05 for o in open_set)
            accent = 1.0 if abs(off % 1.0) < 1e-4 else 0.70
            out.append((bar_start + off, step * 0.6,
                        OH if is_open else H,
                        T.iclip(68 * accent, 28, 108)))
            k += 1
        if heavy and bar_idx % 2 == 1 and bpb >= 4.0:
            out.append((bar_start + bpb - 0.25, 0.25, GM_DRUMS["ride"], 60))
        return out

    # ------------------------------------------------------------------
    @classmethod
    def render_comp_event(cls, template_name: str, start: float, dur: float,
                          pitches: Sequence[int], vel: int,
                          override_mode: Optional[str] = None) -> List[Note]:
        """Sinh hợp âm đệm theo template groove."""
        tmpl = cls.get(template_name)
        mode = override_mode or tmpl.get("comp_mode", "sustain")
        out: List[Note] = []
        if mode == "sustain":
            for p in pitches:
                out.append((start, dur * 0.96, p, vel))
        elif mode == "pulse":
            steps = max(1, int(round(dur / 0.5)))
            for k in range(steps):
                v = int(vel * (1.0 if k % 2 == 0 else 0.78))
                for p in pitches:
                    out.append((start + k * 0.5, 0.42, p, v))
        else:
            bpb = float(tmpl.get("bpb", 4.0))
            offsets = tmpl.get("comp_offsets", [(0.0, 0.35), (1.5, 0.35), (2.5, 0.35)])
            bar_pos = 0.0
            while bar_pos < dur - 1e-6:
                for off, odur in offsets:
                    t = bar_pos + off
                    if t >= dur - 1e-6:
                        continue
                    d = min(odur, dur - t)
                    for p in pitches:
                        out.append((start + t, max(0.15, d), p, int(vel * 1.02)))
                bar_pos += bpb
        return out

    # ------------------------------------------------------------------
    @classmethod
    def overlay_bass(cls, harmony, template_name: str,
                     vel_base: int = 78) -> List[Note]:
        """Phủ pattern bass theo groove lên harmony.events (nếu muốn groove rõ hơn)."""
        tmpl = cls.get(template_name)
        offsets = tmpl.get("bass_offsets", [(0.0, 1.5), (2.0, 1.5)])
        bpb = float(tmpl.get("bpb", 4.0))
        out: List[Note] = []
        for ev in harmony.events:
            if not ev.pitches:
                continue
            root = min(ev.pitches) - 12
            fifth = root + 7
            bar_pos = 0.0
            while bar_pos < ev.dur - 1e-6:
                for idx, (off, odur) in enumerate(offsets):
                    t = bar_pos + off
                    if t >= ev.dur - 1e-6:
                        continue
                    d = min(odur, ev.dur - t)
                    pitch = root if (idx % 2 == 0 or ev.dur <= 2.0) else fifth
                    pitch = T.iclip(pitch, 28, 52)
                    vel = T.iclip(vel_base if idx == 0 else int(vel_base * 0.88), 36, 118)
                    out.append((ev.start + t, max(0.2, d), pitch, vel))
                bar_pos += bpb
        return T.sort_notes(out)
