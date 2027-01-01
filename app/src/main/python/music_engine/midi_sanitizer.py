"""MidiSanitizer - làm sạch MIDI file + notes list."""
import numpy as np
import mido


class MidiSanitizer:
    @staticmethod
    def sanitize_midi_file(midi_path: str, out_path: str = None,
                           quantize_ticks: int = 15,
                           min_note_dur_ticks: int = 30,
                           velocity_range=(35, 120),
                           pitch_range=(24, 96)):
        if out_path is None:
            out_path = midi_path
        try:
            mid = mido.MidiFile(midi_path)
            tpb = mid.ticks_per_beat
            new_mid = mido.MidiFile(ticks_per_beat=tpb)
            for track in mid.tracks:
                new_track = mido.MidiTrack()
                name = getattr(track, "name", "Track")
                new_track.append(mido.MetaMessage("track_name", name=name, time=0))
                events = []
                t = 0
                active = {}
                for msg in track:
                    t += msg.time
                    if msg.type == "note_on" and msg.velocity > 0:
                        active[msg.note] = (t, msg.velocity)
                    elif (msg.type == "note_off"
                          or (msg.type == "note_on" and msg.velocity == 0)):
                        if msg.note in active:
                            start_t, vel = active.pop(msg.note)
                            dur_t = t - start_t
                            if dur_t < min_note_dur_ticks:
                                continue
                            if not (pitch_range[0] <= msg.note <= pitch_range[1]):
                                continue
                            vel = max(velocity_range[0],
                                      min(velocity_range[1], vel))
                            if quantize_ticks > 0:
                                start_t = (round(start_t / quantize_ticks)
                                           * quantize_ticks)
                                dur_t = max(
                                    min_note_dur_ticks,
                                    round(dur_t / quantize_ticks) * quantize_ticks)
                            events.append((start_t, dur_t, msg.note, vel))
                events.sort(key=lambda e: (e[0], e[2]))
                last_end = {}
                for (st, dur, pitch, vel) in events:
                    if pitch in last_end and st < last_end[pitch]:
                        st = last_end[pitch] + 5
                    new_track.append(mido.Message(
                        "note_on", note=pitch, velocity=vel,
                        time=max(0, st - t)))
                    new_track.append(mido.Message(
                        "note_off", note=pitch, velocity=0, time=dur))
                    t = st + dur
                    last_end[pitch] = st + dur
                new_mid.tracks.append(new_track)
            new_mid.save(out_path)
            return True
        except Exception as e:
            print(f"  ⚠️ MidiSanitizer lỗi: {e}")
            return False

    @staticmethod
    def repair_notes_list(notes, max_leap: int = 12, max_dur_beats: float = 4.0):
        if not notes:
            return []
        out = []
        prev_pitch = None
        for (s, d, p, v) in notes:
            d = max(0.05, min(max_dur_beats, float(d)))
            p = int(np.clip(int(p), 24, 96))
            v = int(np.clip(int(v), 30, 120))
            if prev_pitch is not None and abs(p - prev_pitch) > max_leap:
                p = prev_pitch + (max_leap if p > prev_pitch else -max_leap)
                p = int(np.clip(p, 24, 96))
            out.append((max(0.0, float(s)), d, p, v))
            prev_pitch = p
        out.sort(key=lambda n: n[0])
        return out