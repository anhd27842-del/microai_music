"""GrooveEngine - swing, humanize, phrase dynamics."""
import random
import numpy as np


class GrooveEngine:
    @staticmethod
    def apply_swing(notes, swing, bpb):
        if swing <= 0:
            return notes
        out = []
        for (s, d, p, v) in notes:
            bp = s % bpb
            eighth = round(bp * 2) / 2
            offset = (bp - eighth) * swing * 0.3
            out.append((max(0, s + offset), d, p, v))
        return out

    @staticmethod
    def humanize(notes, tj=0.015, vj=6):
        return [
            (max(0, s + random.uniform(-tj, tj)) if s > 0.1 else s,
             d, int(np.clip(p, 0, 127)),
             int(np.clip(v + random.randint(-vj, vj), 20, 127)))
            for (s, d, p, v) in notes
        ]

    @staticmethod
    def apply_phrase_dynamics(notes):
        out = []
        phrase_len = 8
        for i, (s, d, p, v) in enumerate(notes):
            phase = i % phrase_len
            if phase == 0:
                v = min(127, int(v * 1.15))
            elif phase == phrase_len - 1:
                v = max(20, int(v * 0.85))
            out.append((s, d, p, v))
        return out