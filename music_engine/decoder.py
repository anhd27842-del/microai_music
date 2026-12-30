"""MidiTokDecoder - decode tokens (FIXED 18.4: hỗ trợ Note_Off)."""
import numpy as np


class MidiTokDecoder:
    """Decoder thông minh: hỗ trợ REMI cơ bản + Note_Off mở rộng."""

    # Default mapping — sẽ override bằng detect()
    DEFAULT_MAP = {
        "bar_id": 4,
        # REMI cơ bản
        "pitch_start": 5, "pitch_count": 88,
        "vel_start": 93, "vel_count": 32,
        "dur_start": 125, "dur_count": 64,
        "pos_start": 189, "pos_count": 32,
        # Note_Off (nếu có)
        "note_off_start": 221, "note_off_count": 88,
    }

    def __init__(self, tok, tpb=480, beats_per_bar=4.0):
        self.tok = tok
        self.tpb = tpb
        self.beats_per_bar = beats_per_bar
        self.map = dict(self.DEFAULT_MAP)
        self.special = {"pad": 0, "bos": 1, "eos": 2, "mask": 3, "bar": 4}
        self._detect()

    def _detect(self):
        """Auto-detect vocab structure từ tokenizer."""
        vocab = getattr(self.tok, "vocab", None)
        if not vocab:
            print("  ⚠️ Không có vocab → dùng DEFAULT_MAP")
            return

        # Scan vocab
        groups = {}
        for name, idx in vocab.items():
            if not isinstance(name, str):
                continue
            low = name.lower()
            if low in ("pad", "pad_none"):
                self.special["pad"] = int(idx)
            elif low in ("bos", "bos_none"):
                self.special["bos"] = int(idx)
            elif low in ("eos", "eos_none"):
                self.special["eos"] = int(idx)
            elif low in ("mask", "mask_none"):
                self.special["mask"] = int(idx)
            elif low == "bar" or low == "bar_none":
                self.special["bar"] = int(idx)
            elif "_" in name:
                prefix = name.rsplit("_", 1)[0].lower()
                groups.setdefault(prefix, []).append((name, int(idx)))

        # Map groups
        for gname, items in groups.items():
            items.sort(key=lambda x: x[1])
            lo = items[0][1]
            cnt = len(items)
            hi = items[-1][1]

            if "pitch" in gname and "off" not in gname:
                self.map["pitch_start"] = lo
                self.map["pitch_count"] = cnt
            elif "note" in gname and "on" in gname:
                self.map["pitch_start"] = lo
                self.map["pitch_count"] = cnt
            elif "note" in gname and "off" in gname:
                self.map["note_off_start"] = lo
                self.map["note_off_count"] = cnt
            elif "vel" in gname:
                self.map["vel_start"] = lo
                self.map["vel_count"] = cnt
            elif "dur" in gname:
                self.map["dur_start"] = lo
                self.map["dur_count"] = cnt
            elif "pos" in gname:
                self.map["pos_start"] = lo
                self.map["pos_count"] = cnt

        print(f"  ✅ Decoder map:")
        print(f"     Pitch    : {self.map['pitch_start']}..{self.map['pitch_start']+self.map['pitch_count']-1}")
        print(f"     Velocity : {self.map['vel_start']}..{self.map['vel_start']+self.map['vel_count']-1}")
        print(f"     Duration : {self.map['dur_start']}..{self.map['dur_start']+self.map['dur_count']-1}")
        print(f"     Position : {self.map['pos_start']}..{self.map['pos_start']+self.map['pos_count']-1}")
        if "note_off_start" in self.map:
            print(f"     Note_Off : {self.map['note_off_start']}..{self.map['note_off_start']+self.map['note_off_count']-1}")
        print(f"     Bar      : {self.special['bar']}")

    # ------------------------------------------------------------------
    def _is_bar(self, t):
        return t == self.special.get("bar", 4)

    def _pitch(self, t):
        s = self.map["pitch_start"]
        n = self.map["pitch_count"]
        return (t - s + 21) if s <= t < s + n else None

    def _note_off(self, t):
        if "note_off_start" not in self.map:
            return None
        s = self.map["note_off_start"]
        n = self.map["note_off_count"]
        return (t - s + 21) if s <= t < s + n else None

    def _dur(self, t):
        s = self.map["dur_start"]
        n = self.map["dur_count"]
        if s <= t < s + n:
            # Duration token: 125 → 0.1.8 (=1 beat), 188 → 12.0.4 (=12 beats)
            return min(self.beats_per_bar, 0.1 + (t - s) * 0.185)
        return None

    def _vel(self, t):
        s = self.map["vel_start"]
        n = self.map["vel_count"]
        if s <= t < s + n:
            return int(20 + ((t - s) / max(1, n - 1)) * 107)
        return None

    def _pos(self, t):
        s = self.map["pos_start"]
        n = self.map["pos_count"]
        if s <= t < s + n:
            return (t - s) * 0.25  # 0..7.75
        return None

    # ------------------------------------------------------------------
    def extract_notes(self, tokens):
        """Decode tokens → list notes.
        Hỗ trợ REMI cơ bản + Note_Off (nếu có).
        """
        toks = [int(t) for t in tokens
                if t not in (self.special["pad"], self.special["bos"],
                             self.special["eos"], self.special["mask"])]

        notes = []
        bar_count = 0
        cur_pitch = None
        cur_vel = 80
        cur_dur = 1.0
        cur_pos = None
        open_notes = []  # Track open notes nếu dùng Note_Off

        for t in toks:
            # Bar
            if self._is_bar(t):
                # Flush note đang mở
                if cur_pitch is not None:
                    start = bar_count * self.beats_per_bar + (cur_pos or 0.0)
                    notes.append((start, cur_dur, cur_pitch, cur_vel))
                    cur_pitch = None
                bar_count += 1
                continue

            # Pitch
            p = self._pitch(t)
            if p is not None:
                if cur_pitch is not None:
                    start = bar_count * self.beats_per_bar + (cur_pos or 0.0)
                    notes.append((start, cur_dur, cur_pitch, cur_vel))
                cur_pitch = p
                cur_vel = 80
                cur_dur = 1.0
                cur_pos = None
                continue

            # Note_Off (nếu có)
            p_off = self._note_off(t)
            if p_off is not None:
                if cur_pitch is not None and p_off == cur_pitch:
                    start = bar_count * self.beats_per_bar + (cur_pos or 0.0)
                    notes.append((start, cur_dur, cur_pitch, cur_vel))
                    cur_pitch = None
                continue

            # Velocity
            v = self._vel(t)
            if v is not None and cur_pitch is not None:
                cur_vel = v
                continue

            # Duration
            d = self._dur(t)
            if d is not None and cur_pitch is not None:
                cur_dur = d
                continue

            # Position
            pos = self._pos(t)
            if pos is not None and cur_pitch is not None:
                cur_pos = pos
                continue

        # Flush note cuối
        if cur_pitch is not None:
            start = bar_count * self.beats_per_bar + (cur_pos or 0.0)
            notes.append((start, cur_dur, cur_pitch, cur_vel))

        return notes

    # ------------------------------------------------------------------
    def notes_total_beats(self, tokens):
        """Tính beat THỰC từ note cuối."""
        notes = self.extract_notes(tokens)
        if notes:
            return max((s + d) for (s, d, _, _) in notes)
        return 0.0

    # ------------------------------------------------------------------
    @staticmethod
    def safe_note(s, d, p, v):
        return (max(0.0, float(s)), max(0.05, float(d)),
                int(np.clip(int(p), 21, 108)),
                int(np.clip(int(v), 1, 127)))