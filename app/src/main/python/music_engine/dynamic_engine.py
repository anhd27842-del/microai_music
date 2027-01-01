"""DynamicEngine - áp dụng dynamic arc."""
import random
from .constants import DYNAMIC_ARC


class DynamicEngine:
    @staticmethod
    def apply_arc(notes, sections, total_beats, base_vel=80):
        out = []
        boundaries, t = [], 0.0
        for sec, ratio in sections:
            sb = total_beats * ratio
            boundaries.append((t, t + sb, DYNAMIC_ARC.get(sec, 0.6)))
            t += sb
        for (s, d, p, v) in notes:
            level = 0.6
            for (b0, b1, lv) in boundaries:
                if b0 <= s < b1:
                    level = lv
                    break
            nv = int(base_vel * (0.5 + level) * random.uniform(0.95, 1.05))
            out.append((s, d, p, max(30, min(127, nv))))
        return out