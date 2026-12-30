"""MusicCritic - chấm điểm tổng thể, penalize số nốt ít."""
import math
import mido
from .constants import SCALES

class MusicCritic:
    @staticmethod
    def _extract_from_midi(midi_path: str):
        try:
            mid = mido.MidiFile(midi_path)
            tpb = mid.ticks_per_beat
            notes = []
            for track in mid.tracks:
                t = 0
                active = {}
                for msg in track:
                    t += msg.time
                    if msg.type == "note_on" and msg.velocity > 0:
                        active[msg.note] = (t, msg.velocity)
                    elif msg.type == "note_off" or (msg.type == "note_on" and msg.velocity == 0):
                        if msg.note in active:
                            start_t, vel = active.pop(msg.note)
                            notes.append((start_t / tpb, (t - start_t) / tpb,
                                          msg.note, vel))
            notes.sort(key=lambda n: n[0])
            return notes
        except Exception:
            return []

    @staticmethod
    def score(midi_path: str, spec, notes=None, novelty_tracker=None):
        if notes is None:
            notes = MusicCritic._extract_from_midi(midi_path)
        if not notes:
            return {"total": 0.0, "reason": "no_notes", "n_notes": 0}

        beats = max((s + d) for (s, d, _, _) in notes)
        duration_sec = beats * 60.0 / max(spec.bpm, 1)

        root = spec.root_pitch
        scale = set(SCALES.get(spec.scale_type, SCALES["major"]))
        in_scale = sum(1 for (_, _, p, _) in notes
                       if (p - root) % 12 in scale) / len(notes)

        jumps = sum(1 for i in range(1, len(notes))
                    if abs(notes[i][2] - notes[i-1][2]) > 12) / max(1, len(notes) - 1)

        bar_align = sum(1 for (s, _, _, _) in notes
                        if abs(s % spec.beats_per_bar) < 0.25) / len(notes)

        density = len(notes) / max(1.0, beats)
        density_score = min(1.0, density / 2.0)

        n_notes = len(notes)
        # FIX: penalize mạnh hơn khi ít nốt
        if n_notes < 4:
            notes_score = 0.0
            in_scale_factor = 0.2  # không cộng điểm scale ảo
        elif n_notes < 8:
            notes_score = 0.2
            in_scale_factor = 0.5
        elif n_notes < 16:
            notes_score = 0.5
            in_scale_factor = 0.8
        elif n_notes < 32:
            notes_score = 0.8
            in_scale_factor = 1.0
        else:
            notes_score = 1.0
            in_scale_factor = 1.0

        velocity_spread = 0.0
        if n_notes >= 4:
            vels = [v for (_, _, _, v) in notes]
            mean_v = sum(vels) / len(vels)
            velocity_spread = math.sqrt(
                sum((v - mean_v) ** 2 for v in vels) / len(vels)) / 127.0

        novelty = 1.0
        if novelty_tracker is not None:
            try:
                is_sim, sim_val = novelty_tracker.is_too_similar(notes, threshold=0.85)
                novelty = 1.0 - sim_val
            except Exception:
                novelty = 1.0

        total = (
            in_scale * in_scale_factor * 25 +
            (1 - jumps) * 15 +
            bar_align * 10 +
            density_score * 10 +
            min(1.0, duration_sec / 20.0) * 15 +
            novelty * 10 +
            notes_score * 15
        )
        return {
            "total": round(total, 2),
            "duration_sec": round(duration_sec, 2),
            "in_scale": round(in_scale, 3),
            "jump_ratio": round(jumps, 3),
            "bar_align": round(bar_align, 3),
            "density": round(density, 3),
            "velocity_spread": round(velocity_spread, 3),
            "novelty": round(novelty, 3),
            "n_notes": n_notes,
            "notes_score": round(notes_score, 2),
        }
