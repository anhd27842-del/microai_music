"""
remi_decoder.py - Giải mã token REMI sang nốt nhạc (thuần Python, không cần numpy).

Bản mới thay thế MidiTokDecoder cũ:
  * Không phụ thuộc numpy (chạy được trên Termux/Android thuần Python).
  * Decode theo chuẩn REMI: bar_id, note_on, duration, velocity.
  * Tự dò vocab từ tokenizer nếu có, ngược lại dùng bản đồ mặc định.
  * Tính tổng beat chính xác (không nhảy vọt khi nhiều bar token liền nhau).
"""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

Note = Tuple[float, float, int, int]


class RemiDecoder:
    """Decoder REMI thuần Python."""

    FALLBACK_MAP = {
        "bar_id": 4,
        "note_on_start": 11, "note_on_count": 128,
        "note_off_start": 139, "note_off_count": 128,
        "vel_start": 267, "vel_count": 32,
        "dur_start": 299, "dur_count": 64,
    }

    def __init__(self, tok=None, tpb: int = 480, beats_per_bar: float = 4.0):
        self.tok = tok
        self.tpb = tpb
        self.beats_per_bar = beats_per_bar
        self.map = dict(self.FALLBACK_MAP)
        self._detect(tok)

    # ------------------------------------------------------------------
    def _detect(self, tok) -> None:
        """Dò chỉ số token từ vocab của tokenizer (nếu có)."""
        vocab = getattr(tok, "vocab", None) if tok else None
        if not vocab:
            return
        try:
            groups: Dict[str, List[Tuple[int, int]]] = {}
            for name, idx in vocab.items():
                if not isinstance(name, str):
                    continue
                if name in ("PAD", "BOS", "EOS", "UNK", "PAD_None", "MASK"):
                    continue
                parts = name.rsplit("_", 1)
                if len(parts) == 2 and parts[1].lstrip("-").isdigit():
                    groups.setdefault(parts[0], []).append((int(parts[1]), int(idx)))
            for name, idx in vocab.items():
                if isinstance(name, str) and name.lower() == "bar":
                    self.map["bar_id"] = int(idx)
                    break
            for prefix, items in groups.items():
                items.sort()
                lo, hi = items[0][1], items[-1][1]
                pl = prefix.lower()
                if "note" in pl and "on" in pl:
                    self.map["note_on_start"], self.map["note_on_count"] = lo, hi - lo + 1
                elif "duration" in pl or pl == "dur":
                    self.map["dur_start"], self.map["dur_count"] = lo, hi - lo + 1
                elif "velocity" in pl or pl == "vel":
                    self.map["vel_start"], self.map["vel_count"] = lo, hi - lo + 1
        except Exception:
            pass  # giữ bản đồ mặc định

    # ------------------------------------------------------------------
    def _is_bar(self, t: int) -> bool:
        return t == self.map["bar_id"]

    def _note_on(self, t: int) -> Optional[int]:
        s, n = self.map["note_on_start"], self.map["note_on_count"]
        return (t - s) if s <= t < s + n else None

    def _dur(self, t: int) -> Optional[float]:
        s, n = self.map["dur_start"], self.map["dur_count"]
        if s <= t < s + n:
            return min(self.beats_per_bar, (t - s + 1) * 0.5)
        return None

    def _vel(self, t: int) -> Optional[int]:
        s, n = self.map["vel_start"], self.map["vel_count"]
        if s <= t < s + n:
            return int(20 + ((t - s) / max(1, n - 1)) * 107)
        return None

    # ------------------------------------------------------------------
    def extract_notes(self, tokens: Sequence[int]) -> List[Note]:
        """Decode tokens REMI → danh sách nốt (start_beat, dur_beat, pitch, vel)."""
        toks = [int(t) for t in tokens if t not in (0, 2, 3)]
        notes: List[Note] = []
        bar_count = 0
        cur_beat = 0.0
        cur_pitch: Optional[int] = None
        cur_vel = 80
        cur_dur = 1.0
        last_pitch: Optional[int] = None
        for t in toks:
            if self._is_bar(t):
                if cur_pitch is not None:
                    notes.append((cur_beat, cur_dur, cur_pitch, cur_vel))
                    cur_pitch = None
                bar_count += 1
                cur_beat = bar_count * self.beats_per_bar
                continue
            p = self._note_on(t)
            if p is not None:
                if cur_pitch is not None:
                    notes.append((cur_beat, cur_dur, cur_pitch, cur_vel))
                    cur_beat += cur_dur
                if last_pitch is not None and (last_pitch == p or abs(last_pitch - p) < 2):
                    cur_beat += 0.5
                last_pitch = p
                cur_pitch, cur_vel, cur_dur = p, 80, 1.0
                continue
            d = self._dur(t)
            if d is not None and cur_pitch is not None:
                cur_dur = d
                continue
            v = self._vel(t)
            if v is not None and cur_pitch is not None:
                cur_vel = v
                continue
        if cur_pitch is not None:
            notes.append((cur_beat, cur_dur, cur_pitch, cur_vel))
        return notes

    def notes_total_beats(self, tokens: Sequence[int]) -> float:
        """Tổng beat thực tế = số bar token × beats_per_bar + nốt cuối trong bar hiện tại."""
        toks = [int(t) for t in tokens if t not in (0, 2, 3)]
        bar_count = sum(1 for t in toks if self._is_bar(t))
        notes = self.extract_notes(toks)
        if notes:
            last_note_end = max((s + d) for (s, d, _, _) in notes)
            return max(bar_count * self.beats_per_bar, last_note_end)
        return bar_count * self.beats_per_bar

    @staticmethod
    def safe_note(s, d, p, v):
        return (max(0.0, float(s)), max(0.05, float(d)),
                max(21, min(108, int(p))), max(1, min(127, int(v))))
