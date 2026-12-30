"""DurationGuard - chống nhạc 1-2 giây."""
import os
import mido
from typing import Tuple

class DurationGuard:
    @staticmethod
    def check_midi(midi_path: str, min_sec: float = 5.0) -> Tuple[bool, float, int]:
        """Trả về (ok, duration_sec, n_notes)."""
        if not os.path.exists(midi_path):
            return False, 0.0, 0
        try:
            mid = mido.MidiFile(midi_path)
            dur = mid.length
            n_notes = 0
            for track in mid.tracks:
                for msg in track:
                    if msg.type == "note_on" and msg.velocity > 0:
                        n_notes += 1
            ok = dur >= min_sec and n_notes >= 4
            return ok, dur, n_notes
        except Exception:
            return False, 0.0, 0

    @staticmethod
    def check_notes(notes, min_notes: int = 12) -> bool:
        return len(notes) >= min_notes

    @staticmethod
    def retry_params(attempt: int, base_duration: float, base_temp: float) -> Tuple[float, float]:
        new_dur = min(180.0, base_duration * (1.25 ** attempt))
        new_temp = min(1.30, base_temp + 0.05 * attempt)
        return new_dur, new_temp