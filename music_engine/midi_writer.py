"""write_midi_from_notes - ghi MIDI trực tiếp từ notes."""
import mido
from .constants import INSTRUMENTS


def write_midi_from_notes(notes, out_path: str, spec):
    try:
        tpb = 480
        mid = mido.MidiFile(ticks_per_beat=tpb)
        track = mido.MidiTrack()
        mid.tracks.append(track)

        tempo = mido.bpm2tempo(spec.bpm)
        track.append(mido.MetaMessage("set_tempo", tempo=tempo, time=0))
        track.append(mido.MetaMessage(
            "time_signature",
            numerator=spec.time_signature[0],
            denominator=spec.time_signature[1], time=0))

        program = INSTRUMENTS.get(spec.instrument, 0)
        track.append(mido.Message("program_change", program=program, time=0))

        events = []
        for (s, d, p, v) in notes:
            start_tick = int(round(s * tpb))
            dur_tick = max(1, int(round(d * tpb)))
            events.append((start_tick, 1, p, v))
            events.append((start_tick + dur_tick, 0, p, 0))
        events.sort(key=lambda e: (e[0], e[1]))

        last_tick = 0
        for (tick, is_on, pitch, vel) in events:
            delta = max(0, tick - last_tick)
            if is_on:
                track.append(mido.Message(
                    "note_on", note=int(pitch), velocity=int(vel), time=delta))
            else:
                track.append(mido.Message(
                    "note_off", note=int(pitch), velocity=0, time=delta))
            last_tick = tick

        track.append(mido.MetaMessage("end_of_track", time=0))
        mid.save(out_path)
        return True
    except Exception as e:
        print(f"  ⚠️ write_midi_from_notes lỗi: {e}")
        return False