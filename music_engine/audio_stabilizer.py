"""AudioStabilizer - ổn định âm thanh, KHÔNG cắt quá nhiều notes."""
import numpy as np
from .midi_sanitizer import MidiSanitizer

class AudioStabilizer:
    @staticmethod
    def normalize_velocities(notes, target_mean: int = 80, tolerance: int = 25):
        if not notes:
            return notes
        vels = [v for (_, _, _, v) in notes]
        mean_v = sum(vels) / len(vels)
        if mean_v < 1:
            return notes
        scale = target_mean / mean_v
        out = []
        for (s, d, p, v) in notes:
            new_v = int(max(target_mean - tolerance,
                            min(target_mean + tolerance, v * scale)))
            out.append((s, d, p, new_v))
        return out

    @staticmethod
    def add_fade_in_out(notes, fade_beats: float = 1.0, fade_vel_min: int = 40):
        if len(notes) < 4:
            return notes
        notes = sorted(notes, key=lambda n: n[0])
        total_beats = max((s + d) for (s, d, _, _) in notes)
        out = []
        for (s, d, p, v) in notes:
            if s < fade_beats:
                factor = fade_vel_min / 80.0 + (1 - fade_vel_min / 80.0) * (s / fade_beats)
                v = int(max(30, min(127, v * factor)))
            elif total_beats - (s + d) < fade_beats:
                factor = fade_vel_min / 80.0 + (1 - fade_vel_min / 80.0) * ((total_beats - s) / fade_beats)
                v = int(max(30, min(127, v * factor)))
            out.append((s, d, p, v))
        return out

    @staticmethod
    def balance_tracks(notes, target_density: float = 1.0, min_keep: int = 8):
        if not notes:
            return notes
        total_beats = max((s + d) for (s, d, _, _) in notes)
        if total_beats < 1:
            return notes
        density = len(notes) / total_beats
        if density > target_density * 2.5:
            sorted_notes = sorted(notes, key=lambda n: -n[3])
            keep_n = max(min_keep, int(len(notes) * 0.7))
            kept = sorted_notes[:keep_n]
            kept.sort(key=lambda n: n[0])
            return kept
        return notes

    @staticmethod
    def stabilize_all(notes, min_notes: int = 8):
        if not notes:
            return notes
        original_len = len(notes)
        notes = MidiSanitizer.repair_notes_list(notes)
        notes = AudioStabilizer.normalize_velocities(notes)
        notes = AudioStabilizer.balance_tracks(notes, min_keep=min_notes)
        notes = AudioStabilizer.add_fade_in_out(notes)
        if len(notes) < min_notes:
            print(f"  ⚠️ AudioStabilizer: chỉ còn {len(notes)}/{original_len} notes")
        return notes