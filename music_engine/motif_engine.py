"""MotifEngine - biến tấu motif."""
import numpy as np


class MotifEngine:
    @staticmethod
    def extract(notes, root, max_len=8):
        return [(p - root, d) for (s, d, p, v) in notes[:max_len]] if notes else []

    @staticmethod
    def transform(motif, ttype, root):
        if not motif:
            return []
        out, t = [], 0.0

        def sp(p):
            p = int(p)
            while p < 36:
                p += 12
            while p > 96:
                p -= 12
            return int(np.clip(p, 21, 108))

        if ttype == "transpose_up":
            for off, dur in motif:
                out.append((t, dur, sp(root + off + 12), 100))
                t += dur
        elif ttype == "transpose_down":
            for off, dur in motif:
                out.append((t, dur, sp(root + off - 12), 100))
                t += dur
        elif ttype == "invert":
            for off, dur in motif:
                out.append((t, dur, sp(root - off), 100))
                t += dur
        elif ttype == "retrograde":
            for off, dur in reversed(motif):
                out.append((t, dur, sp(root + off), 100))
                t += dur
        elif ttype == "augment":
            for off, dur in motif:
                out.append((t, dur * 2, sp(root + off), 100))
                t += dur * 2
        elif ttype == "diminish":
            for off, dur in motif:
                nd = max(0.25, dur / 2)
                out.append((t, nd, sp(root + off), 100))
                t += nd
        elif ttype == "sequence":
            half = max(1, len(motif) // 2)
            for i, (off, dur) in enumerate(motif):
                out.append((t, dur, sp(root + off + (i // half) * 2), 100))
                t += dur
        else:
            for off, dur in motif:
                out.append((t, dur, sp(root + off), 100))
                t += dur
        return out