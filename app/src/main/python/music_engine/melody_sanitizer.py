"""MelodySanitizer - làm sạch giai điệu."""
import numpy as np
from .constants import SCALES


class MelodySanitizer:
    @staticmethod
    def snap_to_scale(pitch, spec, max_dist=6):
        root = spec.root_pitch
        scale = SCALES.get(spec.scale_type, SCALES["major"])
        pc = (pitch - root) % 12
        if pc in scale:
            return pitch
        best_p, best_d = pitch, 999
        for oct_off in (-12, 0, 12):
            for interval in scale:
                cand = root + oct_off + interval
                while cand < pitch - 12:
                    cand += 12
                while cand > pitch + 12:
                    cand -= 12
                dd = abs(cand - pitch)
                if dd < best_d:
                    best_d, best_p = dd, cand
        return best_p if best_d <= max_dist else pitch

    @staticmethod
    def fix_outlier_jumps(notes, spec, max_leap=12):
        if len(notes) < 2:
            return notes
        out = [notes[0]]
        for i in range(1, len(notes)):
            s, d, p, v = notes[i]
            prev_p = out[-1][2]
            if abs(p - prev_p) > max_leap:
                direction = 1 if p > prev_p else -1
                new_p = MelodySanitizer.snap_to_scale(
                    prev_p + direction * max_leap, spec)
                new_p = int(np.clip(new_p, 21, 108))
                out.append((s, d, new_p, v))
            else:
                out.append((s, d, p, v))
        return out

    @staticmethod
    def fix_duration_outliers(notes, max_dur_beats=4.0):
        if not notes:
            return notes
        durations = [d for (_, d, _, _) in notes]
        median = sorted(durations)[len(durations) // 2]
        cap = min(max_dur_beats, max(1.0, median * 4))
        return [(s, min(d, cap), p, v) for (s, d, p, v) in notes]

    @staticmethod
    def fix_motif_jumps(notes, spec, max_first_leap=12):
        if len(notes) < 9:
            return notes
        out = [notes[0]]
        for i in range(1, min(9, len(notes))):
            s, d, p, v = notes[i]
            prev_p = out[-1][2]
            if abs(p - prev_p) > max_first_leap:
                new_p = MelodySanitizer.snap_to_scale(
                    prev_p + (max_first_leap if p > prev_p else -max_first_leap),
                    spec)
                new_p = int(np.clip(new_p, 21, 108))
                out.append((s, d, new_p, v))
            else:
                out.append((s, d, p, v))
        out.extend(notes[9:])
        return out

    @staticmethod
    def sanitize(notes, chords, spec):
        if not notes:
            return notes, {}
        before = len(notes)
        notes = MelodySanitizer.fix_duration_outliers(notes, 4.0)
        notes = MelodySanitizer.fix_outlier_jumps(notes, spec, 12)
        notes = MelodySanitizer.fix_outlier_jumps(notes, spec, 12)
        notes = MelodySanitizer.fix_motif_jumps(notes, spec, 12)
        notes.sort(key=lambda n: n[0])
        return notes, {"before": before, "after": len(notes)}