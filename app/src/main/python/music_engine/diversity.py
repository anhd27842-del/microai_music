"""SectionDiversityEngine - biến tấu chord/arp/drums theo section."""

import random
import numpy as np


class SectionDiversityEngine:
    @staticmethod
    def vary_chord_inversion(chords, section_idx, section_name, bpb):
        if section_idx == 0 or section_name not in ("chorus", "drop", "variation"):
            return chords
        out = []
        for (s, d, p, v) in chords:
            if section_idx % 2 == 1:
                new_p = p + 12 if p + 12 <= 96 else p - 12
            else:
                new_p = p - 12 if p - 12 >= 36 else p + 12
            out.append((s, d, int(np.clip(new_p, 36, 96)), v))
        return out

    @staticmethod
    def vary_drum_subdivision(drum_pattern, section_idx, section_name, energy):
        if section_idx == 0 or energy < 0.5:
            return drum_pattern
        out = []
        for (s, d, p, v) in drum_pattern:
            if section_idx % 2 == 1:
                out.append((s, d, p, v))
                out.append((s + d * 0.5, d * 0.4, p, int(v * 0.7)))
            else:
                if random.random() > 0.25:
                    out.append((s, d, p, v))
        return out

    @staticmethod
    def vary_arp_pattern(arp_notes, section_idx):
        if not arp_notes or section_idx == 0:
            return arp_notes
        if section_idx % 3 == 1:
            return list(reversed(arp_notes))
        elif section_idx % 3 == 2:
            out = []
            for (s, d, p, v) in arp_notes:
                out.append((s, d * 0.5, p, v))
                out.append((s + d * 0.5, d * 0.5, p + 4, int(v * 0.9)))
            return out
        return arp_notes

    @staticmethod
    def vary_pad_envelope(pad_notes, section_idx):
        if not pad_notes or section_idx == 0:
            return pad_notes
        out = []
        for (s, d, p, v) in pad_notes:
            mult = 0.85 if section_idx % 2 == 1 else 1.15
            out.append((s, d * mult, p, v))
        return out