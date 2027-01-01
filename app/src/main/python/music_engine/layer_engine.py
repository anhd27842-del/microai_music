"""LayerEngine - arpeggio + pad theo section."""
import numpy as np
from .constants import SECTION_LAYERS
from .diversity import SectionDiversityEngine


class LayerEngine:
    @staticmethod
    def generate_arpeggio_sectioned(chords, bpb, boundaries, subdivision=0.5):
        if not chords:
            return []
        arp = []
        for (s, d, p, v) in chords:
            sec_name = "verse"
            for item in boundaries:
                bb = item[0]
                sn = item[1]
                if bb <= s:
                    sec_name = sn
            if not SECTION_LAYERS.get(sec_name, {}).get("arp", False):
                continue
            n_steps = min(int(d / subdivision), 8)
            for i in range(n_steps):
                note_pitch = p + (i % 3) * 4
                note_pitch = int(np.clip(note_pitch, 21, 108))
                arp.append((s + i * subdivision, subdivision * 0.8,
                            note_pitch, int(v * 0.5)))
        if arp:
            arp = SectionDiversityEngine.vary_arp_pattern(
                arp, 1 if len(boundaries) > 1 else 0)
        return arp

    @staticmethod
    def generate_pad_sectioned(chords, bpb, boundaries):
        if not chords:
            return []
        pad = []
        for (s, d, p, v) in chords:
            sec_name = "verse"
            for item in boundaries:
                bb = item[0]
                sn = item[1]
                if bb <= s:
                    sec_name = sn
            if not SECTION_LAYERS.get(sec_name, {}).get("pad", False):
                continue
            pad.append((s, min(d * 1.1, bpb * 1.2), p, int(v * 0.65)))
        if pad:
            pad = SectionDiversityEngine.vary_pad_envelope(
                pad, 1 if len(boundaries) > 1 else 0)
        return pad