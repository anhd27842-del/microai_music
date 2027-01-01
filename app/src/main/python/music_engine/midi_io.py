"""
midi_io.py - Đọc/ghi MIDI đa track, THUẦN PYTHON (không cần mido).

Vì sao cần module này?
  Bản cũ ghi mọi nốt vào 1 track duy nhất, và MidiSanitizer làm hỏng delta-time
  (note_on bị kẹp về 0 khi chồng nốt) + đánh mất tempo/program ⇒ nhạc sai nhịp,
  sai nhạc cụ, hợp âm bị vỡ. Module này:
    * Ghi SMF format 1 chuẩn: track 0 chứa tempo/time-sig/key-sig/marker,
      mỗi nhạc cụ 1 track riêng, trống GM ở channel 9.
    * Delta-time tính đúng tuyệt đối (kể cả nốt chồng/hợp âm).
    * Đọc lại đúng cao độ/thời lượng/vận tốc để chấm điểm & QC.
  Nếu có mido thì vẫn dùng định dạng chuẩn - file tương thích mọi DAW.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from .theory import Note, iclip, sort_notes

TPB = 480  # ticks per beat


@dataclass
class Track:
    name: str = "Track"
    program: int = 0
    channel: int = 0
    is_drum: bool = False
    notes: List[Note] = field(default_factory=list)
    cc: List[Tuple[float, int, int]] = field(default_factory=list)  # (beat, ctrl, val)

    def add(self, s, d, p, v):
        self.notes.append((max(0.0, float(s)), max(0.05, float(d)),
                           iclip(p, 0, 127), iclip(v, 1, 127)))

    @property
    def end_beat(self) -> float:
        return max((s + d for (s, d, _, _) in self.notes), default=0.0)


@dataclass
class MidiData:
    tpb: int = TPB
    bpm: float = 120.0
    time_signature: Tuple[int, int] = (4, 4)
    tracks: List[Track] = field(default_factory=list)

    @property
    def all_notes(self) -> List[Note]:
        out: List[Note] = []
        for t in self.tracks:
            out.extend(t.notes)
        return sort_notes(out)

    @property
    def length_beats(self) -> float:
        return max((t.end_beat for t in self.tracks), default=0.0)

    @property
    def length_sec(self) -> float:
        return self.length_beats * 60.0 / max(self.bpm, 1e-6)

    @property
    def n_notes(self) -> int:
        return sum(len(t.notes) for t in self.tracks)


# ---------------------------------------------------------------------------
# Mã hoá SMF
# ---------------------------------------------------------------------------
def _vlq(value: int) -> bytes:
    """Variable-length quantity của chuẩn MIDI."""
    value = max(0, int(value))
    buf = [value & 0x7F]
    value >>= 7
    while value:
        buf.append((value & 0x7F) | 0x80)
        value >>= 7
    return bytes(reversed(buf))


def _meta(kind: int, payload: bytes) -> bytes:
    return b"\xFF" + bytes([kind]) + _vlq(len(payload)) + payload


def _track_chunk(events: List[Tuple[int, bytes]]) -> bytes:
    """events: list (absolute_tick, raw_bytes) - tự sort & tính delta đúng."""
    events = sorted(events, key=lambda e: (e[0], 0 if e[1][:1] == b"\xFF" else 1))
    out = bytearray()
    last = 0
    for tick, raw in events:
        tick = max(last, int(tick))
        out += _vlq(tick - last)
        out += raw
        last = tick
    out += _vlq(0) + _meta(0x2F, b"")  # end of track
    return b"MTrk" + struct.pack(">I", len(out)) + bytes(out)


def _denominator_power(den: int) -> int:
    p = 0
    while (1 << p) < den and p < 7:
        p += 1
    return p


def write_midi(path: str, tracks: Sequence[Track], bpm: float = 120.0,
               time_signature: Tuple[int, int] = (4, 4), tpb: int = TPB,
               markers: Optional[Sequence[Tuple[float, str]]] = None,
               key_name: str = "") -> bool:
    """Ghi file MIDI format 1. Trả về True nếu thành công."""
    try:
        bpm = float(max(20.0, min(300.0, bpm)))
        tempo = int(round(60_000_000.0 / bpm))
        meta_events: List[Tuple[int, bytes]] = [
            (0, _meta(0x03, b"Conductor")),
            (0, _meta(0x51, struct.pack(">I", tempo)[1:])),
            (0, _meta(0x58, bytes([time_signature[0],
                                   _denominator_power(time_signature[1]), 24, 8]))),
        ]
        if key_name:
            meta_events.append((0, _meta(0x59, _key_signature_payload(key_name))))
        for beat, label in (markers or []):
            meta_events.append((int(round(beat * tpb)),
                                _meta(0x06, label.encode("utf-8", "ignore")[:120])))
        chunks = [_track_chunk(meta_events)]

        for idx, tr in enumerate(tracks):
            ch = 9 if tr.is_drum else (tr.channel if tr.channel != 9 else (idx % 8))
            ch = int(iclip(ch, 0, 15))
            ev: List[Tuple[int, bytes]] = [
                (0, _meta(0x03, tr.name.encode("utf-8", "ignore")[:120])),
            ]
            if not tr.is_drum:
                ev.append((0, bytes([0xC0 | ch, iclip(tr.program, 0, 127)])))
            for (beat, ctrl, val) in tr.cc:
                ev.append((int(round(beat * tpb)),
                           bytes([0xB0 | ch, iclip(ctrl, 0, 127), iclip(val, 0, 127)])))
            for (s, d, p, v) in tr.notes:
                on = int(round(max(0.0, s) * tpb))
                off = on + max(1, int(round(max(0.05, d) * tpb)))
                p = iclip(p, 0, 127)
                v = iclip(v, 1, 127)
                ev.append((on, bytes([0x90 | ch, p, v])))
                ev.append((off, bytes([0x80 | ch, p, 64])))
            chunks.append(_track_chunk(ev))

        header = b"MThd" + struct.pack(">IHHH", 6, 1, len(chunks), tpb)
        with open(path, "wb") as f:
            f.write(header)
            for c in chunks:
                f.write(c)
        return True
    except Exception as e:  # pragma: no cover - phòng hờ I/O
        print(f"  ⚠️ write_midi lỗi: {e}")
        return False


def _key_signature_payload(key_name: str) -> bytes:
    """key_name ví dụ 'C', 'Am' → 2 byte (sf, mi)."""
    base = {"C": 0, "G": 1, "D": 2, "A": 3, "E": 4, "B": 5, "F#": 6,
            "F": -1, "Bb": -2, "Eb": -3, "Ab": -4, "Db": -5, "Gb": -6}
    name = key_name.strip()
    minor = name.endswith("m") and name not in ("F#",)
    root = name[:-1] if minor else name
    sf = base.get(root, 0)
    if minor:
        sf = base.get({"A": "C", "E": "G", "B": "D", "F#": "A", "C#": "E",
                       "G#": "B", "D": "F", "G": "Bb", "C": "Eb", "F": "Ab",
                       "Bb": "Db"}.get(root, "C"), 0)
    return struct.pack("bb", iclip(sf, -7, 7), 1 if minor else 0)


# ---------------------------------------------------------------------------
# Giải mã SMF (đủ dùng cho QC, không cần mido)
# ---------------------------------------------------------------------------
def _read_vlq(data: bytes, i: int) -> Tuple[int, int]:
    value = 0
    while i < len(data):
        b = data[i]
        i += 1
        value = (value << 7) | (b & 0x7F)
        if not (b & 0x80):
            break
    return value, i


def read_midi(path: str) -> Optional[MidiData]:
    """Đọc MIDI → MidiData (notes theo beat). Không phụ thuộc mido."""
    try:
        with open(path, "rb") as f:
            data = f.read()
        if data[:4] != b"MThd":
            return None
        hlen = struct.unpack(">I", data[4:8])[0]
        _fmt, ntrk, division = struct.unpack(">HHH", data[8:14])
        tpb = division if division > 0 else TPB
        pos = 8 + hlen
        out = MidiData(tpb=tpb)
        tempo_us = 500_000
        for _ in range(ntrk):
            if data[pos:pos + 4] != b"MTrk":
                break
            length = struct.unpack(">I", data[pos + 4:pos + 8])[0]
            body = data[pos + 8:pos + 8 + length]
            pos += 8 + length
            tr = Track()
            tick = 0
            i = 0
            running = None
            active: Dict[Tuple[int, int], Tuple[int, int]] = {}
            while i < len(body):
                delta, i = _read_vlq(body, i)
                tick += delta
                if i >= len(body):
                    break
                status = body[i]
                if status & 0x80:
                    i += 1
                    running = status
                else:
                    status = running or 0x90
                if status == 0xFF:
                    kind = body[i]
                    i += 1
                    ln, i = _read_vlq(body, i)
                    payload = body[i:i + ln]
                    i += ln
                    if kind == 0x51 and len(payload) == 3:
                        tempo_us = int.from_bytes(payload, "big")
                        out.bpm = round(60_000_000.0 / max(1, tempo_us), 3)
                    elif kind == 0x58 and len(payload) >= 2:
                        out.time_signature = (payload[0], 1 << payload[1])
                    elif kind == 0x03:
                        tr.name = payload.decode("utf-8", "ignore")
                    elif kind == 0x2F:
                        break
                elif status in (0xF0, 0xF7):
                    ln, i = _read_vlq(body, i)
                    i += ln
                else:
                    typ = status & 0xF0
                    ch = status & 0x0F
                    if typ in (0xC0, 0xD0):
                        d1 = body[i]
                        i += 1
                        if typ == 0xC0:
                            tr.program = d1
                            tr.channel = ch
                    else:
                        d1, d2 = body[i], body[i + 1]
                        i += 2
                        tr.channel = ch
                        if ch == 9:
                            tr.is_drum = True
                        if typ == 0x90 and d2 > 0:
                            active[(ch, d1)] = (tick, d2)
                        elif typ == 0x80 or (typ == 0x90 and d2 == 0):
                            st = active.pop((ch, d1), None)
                            if st:
                                tr.notes.append((st[0] / tpb, (tick - st[0]) / tpb,
                                                 d1, st[1]))
                        elif typ == 0xB0:
                            tr.cc.append((tick / tpb, d1, d2))
            for (ch, p), (st, vel) in active.items():
                tr.notes.append((st / tpb, max(0.05, (tick - st) / tpb), p, vel))
            tr.notes = sort_notes(tr.notes)
            if tr.notes or tr.cc or tr.name not in ("", "Conductor"):
                out.tracks.append(tr)
        return out
    except Exception as e:
        print(f"  ⚠️ read_midi lỗi: {e}")
        return None


def notes_from_midi(path: str) -> List[Note]:
    """API tương thích code cũ (MusicCritic._extract_from_midi)."""
    md = read_midi(path)
    return md.all_notes if md else []


def midi_info(path: str) -> Tuple[float, int]:
    """(duration_sec, n_notes) - thay DurationGuard.check_midi bản mido."""
    md = read_midi(path)
    if not md:
        return 0.0, 0
    return md.length_sec, md.n_notes