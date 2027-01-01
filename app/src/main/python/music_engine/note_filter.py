"""NoteFilter - lọc notes theo nhiều tiêu chí."""
import random
import numpy as np
from .constants import SCALES


class NoteFilter:
    @staticmethod
    def filter_silence_gap(notes, max_gap=16.0):
        if len(notes) < 2:
            return notes
        notes = sorted(notes, key=lambda n: n[0])
        out = [notes[0]]
        for i in range(1, len(notes)):
            s, d, p, v = notes[i]
            prev_end = out[-1][0] + out[-1][1]
            if s - prev_end > max_gap:
                out.append((prev_end + 1.0, d, p, v))
            else:
                out.append((s, d, p, v))
        return out

    @staticmethod
    def filter_orphan_notes(notes, min_duration=0.06):
        return [n for n in notes if n[1] >= min_duration]

    @staticmethod
    def filter_duplicate_notes(notes, min_gap=0.02):
        if not notes:
            return notes
        notes = sorted(notes, key=lambda n: (n[0], n[2]))
        out = []
        for n in notes:
            if out and out[-1][2] == n[2] and (n[0] - out[-1][0]) < min_gap:
                continue
            out.append(n)
        return out

    @staticmethod
    def filter_pitch_outliers(notes, low=24, high=96):
        return [(s, d, int(np.clip(p, low, high)), v) for (s, d, p, v) in notes]

    @staticmethod
    def filter_scale_notes(notes, spec, chords=None, tolerance=0.0):
        if not notes:
            return notes
        root = spec.root_pitch
        scale_set = set(SCALES.get(spec.scale_type, SCALES["major"]))
        chord_pcs_by_beat = {}
        if chords:
            for (cs, cd, cp, _) in chords:
                for beat in range(int(cs), int(cs + cd) + 1):
                    chord_pcs_by_beat.setdefault(beat, set()).add((cp - root) % 12)
        out = []
        for (s, d, p, v) in notes:
            pc = (p - root) % 12
            if pc in scale_set:
                out.append((s, d, p, v))
                continue
            is_strong = (
                abs(s % spec.beats_per_bar) < 0.01
                or abs((s % spec.beats_per_bar) - 2.0) < 0.01
            )
            snapped = None
            if is_strong and chords:
                beat = int(s)
                chord_pcs = chord_pcs_by_beat.get(beat, set())
                best_p, best_d = None, 999
                for cp in chord_pcs:
                    for oct_off in (-12, 0, 12, 24):
                        cand = root + cp + oct_off
                        while cand < p - 12:
                            cand += 12
                        while cand > p + 12:
                            cand -= 12
                        if 21 <= cand <= 108:
                            dd = abs(cand - p)
                            if dd < best_d:
                                best_d, best_p = dd, cand
                if best_p is not None and best_d <= 4:
                    snapped = best_p
            if snapped is None:
                best_p, best_d = None, 999
                for oct_off in (-12, 0, 12, 24):
                    for interval in scale_set:
                        cand = root + interval + oct_off
                        while cand < p - 12:
                            cand += 12
                        while cand > p + 12:
                            cand -= 12
                        if 21 <= cand <= 108:
                            dd = abs(cand - p)
                            if dd < best_d:
                                best_d, best_p = dd, cand
                if best_p is not None and best_d <= 3:
                    snapped = best_p
            if snapped is not None:
                out.append((s, d, snapped, v))
            elif tolerance > 0 and random.random() < tolerance:
                out.append((s, d, p, v))
        return out

    @staticmethod
    def filter_time_window(notes, max_beat):
        return [n for n in notes if 0 <= n[0] < max_beat]

    @staticmethod
    def filter_velocity_consistency(notes, min_vel=25, max_vel=120):
        return [(s, d, p, int(np.clip(v, min_vel, max_vel)))
                for (s, d, p, v) in notes]