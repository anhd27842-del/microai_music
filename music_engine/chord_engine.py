"""ChordEngine - tạo hợp âm + bass."""
from .constants import PROGRESSIONS, SECTION_PROGRESSIONS
from .voice_leading import VoiceLeading
from .diversity import SectionDiversityEngine


class ChordEngine:
    @staticmethod
    def make_chords_and_bass(spec, total_bars, boundaries=None,
                             section_idx_map=None):
        root = spec.root_pitch
        default_prog = PROGRESSIONS.get(
            spec.progression_name, PROGRESSIONS["uplifting"])
        chords, bass = [], []
        prev_voicing = None
        for bar in range(total_bars):
            beat = bar * spec.beats_per_bar
            prog = default_prog
            section_name = None
            section_idx = 0
            if boundaries:
                for item in boundaries:
                    if len(item) > 2:
                        bb, sn, si = item
                    else:
                        bb, sn = item[0], item[1]
                        si = 0
                    if bb <= beat:
                        section_name, section_idx = sn, si
                if section_name and section_name in SECTION_PROGRESSIONS:
                    prog = SECTION_PROGRESSIONS[section_name]
            chord_off = prog[bar % len(prog)]
            abs_chord = [root + c for c in chord_off]
            if bar % 2 == 1 and len(abs_chord) >= 3:
                abs_chord = VoiceLeading.invert_chord(abs_chord)
            voicing = (VoiceLeading.voice_chord(abs_chord, prev_voicing)
                       if spec.use_voice_leading else abs_chord)
            prev_voicing = voicing
            start = bar * spec.beats_per_bar
            dur = spec.beats_per_bar
            vel_chord = 55 if section_name in ("intro", "outro", "break") else 65
            bar_chords = [(start, dur, p, vel_chord) for p in voicing]
            if section_idx > 0 and section_name in ("chorus", "drop", "variation"):
                bar_chords = SectionDiversityEngine.vary_chord_inversion(
                    bar_chords, section_idx, section_name, spec.beats_per_bar)
            chords.extend(bar_chords)
            bass_p = max(28, voicing[0] - 12)
            bass.append((start, dur, bass_p, 75))
        return chords, bass