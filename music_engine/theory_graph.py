"""theory_graph.py - Nhạc lý đồ thị, Guided Decoding hợp âm & Biến tấu motif (v20.0).

Bao gồm:
  * #1  MusicTheoryGraph: lọc xác suất chuyển tiếp nốt (max leap, scale, chord tone, repetition penalty)
  * #16 ChordGuidedDecoder: ép nốt theo vòng hợp âm người dùng chọn (vd: "C-Am-F-G")
  * #17 MotifVariations: sinh 5-10 biến tấu tự động từ 1 motif 4-8 nốt (thuần Python)
"""
from __future__ import annotations

import re
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

from .constants import KEY_ROOTS, SCALES

# Note tuples follow (start_beat, dur_beat, pitch, velocity)
NoteTuple = Tuple[float, float, int, int]

_NOTE_PC: Dict[str, int] = {
    "C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3,
    "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8,
    "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11,
}

_CHORD_RE = re.compile(r"^([A-G][#b]?)(.*)$")


def parse_chord_symbol(symbol: str) -> Tuple[int, Set[int]]:
    """Phân tích ký hiệu hợp âm (vd: 'C', 'Am', 'Fmaj7', 'G7', 'Dm7') → (root_pc, chord_pcs)."""
    sym = symbol.strip()
    m = _CHORD_RE.match(sym)
    if not m:
        return 0, {0, 4, 7}
    root_name, qual = m.group(1), m.group(2).lower()
    root_pc = _NOTE_PC.get(root_name, 0)

    if qual.startswith("dim"):
        intervals = [0, 3, 6]
    elif qual.startswith("aug"):
        intervals = [0, 4, 8]
    elif qual.startswith("sus2"):
        intervals = [0, 2, 7]
    elif qual.startswith("sus4"):
        intervals = [0, 5, 7]
    elif qual.startswith("m") and not qual.startswith("maj"):
        intervals = [0, 3, 7]
        if "7" in qual:
            intervals.append(10)
    else:
        intervals = [0, 4, 7]
        if "maj7" in qual:
            intervals.append(11)
        elif "7" in qual:
            intervals.append(10)

    return root_pc, {(root_pc + i) % 12 for i in intervals}


def parse_chord_progression(text: str) -> List[str]:
    """Tách chuỗi hợp âm 'C-Am-F-G' hoặc 'C | Am | F | G' thành list."""
    if not text:
        return ["C", "Am", "F", "G"]
    parts = [p.strip() for p in re.split(r"[-–|,/\s]+", text) if p.strip()]
    return parts or ["C", "Am", "F", "G"]


class ChordGuidedDecoder:
    """#16 Guided Decoding theo vòng hợp âm ở từng ô nhịp."""

    def __init__(self, progression: str | Sequence[str],
                 beats_per_bar: float = 4.0,
                 chord_bonus: float = 2.0,
                 off_chord_penalty: float = -3.0,
                 strict: bool = False):
        self.chords: List[str] = (
            parse_chord_progression(progression)
            if isinstance(progression, str)
            else list(progression) or ["C", "Am", "F", "G"]
        )
        self.beats_per_bar = max(1.0, float(beats_per_bar))
        self.chord_bonus = float(chord_bonus)
        self.off_chord_penalty = float(off_chord_penalty)
        self.strict = bool(strict)
        self._parsed = [parse_chord_symbol(c) for c in self.chords]

    def chord_at_bar(self, bar_idx: int) -> Tuple[str, int, Set[int]]:
        i = int(bar_idx) % len(self._parsed)
        root_pc, pcs = self._parsed[i]
        return self.chords[i], root_pc, pcs

    def chord_at_beat(self, beat: float) -> Tuple[str, int, Set[int]]:
        bar_idx = int(max(0.0, beat) // self.beats_per_bar)
        return self.chord_at_bar(bar_idx)

    def snap_notes_to_chords(self, notes: Sequence[NoteTuple]) -> List[NoteTuple]:
        """Nắn nốt lệch ngoài hợp âm (thuần Python, dùng cho fallback/post-process)."""
        out: List[NoteTuple] = []
        for s, d, p, v in notes:
            _, _, pcs = self.chord_at_beat(s)
            if p % 12 in pcs:
                out.append((s, d, p, v))
            else:
                best_p = min(
                    (cand for cand in range(max(21, p - 6), min(109, p + 7)) if cand % 12 in pcs),
                    key=lambda cand: abs(cand - p),
                    default=p,
                )
                out.append((s, d, best_p, v))
        return out

    def make_logits_processor(self, tok=None, decoder=None, bar_getter=None):
        """Tạo logits_processor ưu tiên/cấm pitch token theo hợp âm của bar hiện tại."""
        pitch_id_to_pc: Dict[int, int] = {}
        vocab = getattr(tok, "vocab", None)
        if isinstance(vocab, dict):
            for name, tid in vocab.items():
                if isinstance(name, str) and name.startswith("Pitch_"):
                    try:
                        pitch_id_to_pc[int(tid)] = int(name.split("_", 1)[1]) % 12
                    except (ValueError, IndexError):
                        pass

        if not pitch_id_to_pc:
            dmap = getattr(decoder, "map", None)
            if isinstance(dmap, dict):
                n_start = dmap.get("pitch_start", dmap.get("note_on_start"))
                n_count = dmap.get("pitch_count", dmap.get("note_on_count"))
                if n_start is not None and n_count is not None:
                    for p in range(21, min(109, 21 + int(n_count))):
                        pitch_id_to_pc[int(n_start) + (p - 21)] = p % 12

        if not pitch_id_to_pc:
            return lambda _idx, logits: logits

        def processor(_idx, logits):
            bar_idx = int(bar_getter()) if bar_getter else 0
            _, _, pcs = self.chord_at_bar(bar_idx)
            max_id = logits.size(-1)
            for tid, pc in pitch_id_to_pc.items():
                if not (0 <= tid < max_id):
                    continue
                if pc in pcs:
                    logits[:, tid] = logits[:, tid] + self.chord_bonus
                else:
                    logits[:, tid] = (
                        -float("inf") if self.strict
                        else logits[:, tid] + self.off_chord_penalty
                    )
            return logits

        return processor


class MusicTheoryGraph:
    """#1 Đồ thị trạng thái nhạc lý để lọc chuyển tiếp nốt hợp lệ."""

    def __init__(self, key: str = "C", scale_type: str = "major",
                 max_leap: int = 12,
                 chord_guide: Optional[ChordGuidedDecoder] = None,
                 motif_repeat_penalty: float = 1.5,
                 repeat_window: int = 4):
        self.key = key
        self.scale_type = scale_type
        self.root_pc = KEY_ROOTS.get(key, 60) % 12
        self.scale_pcs: Set[int] = {
            (self.root_pc + i) % 12 for i in SCALES.get(scale_type, SCALES["major"])
        }
        self.max_leap = int(max_leap)
        self.chord_guide = chord_guide
        self.motif_repeat_penalty = float(motif_repeat_penalty)
        self.repeat_window = max(2, int(repeat_window))
        self._recent_pitches: List[int] = []

    def valid_next_pitches(self, prev_pitch: int, bar_idx: int = 0,
                           low: int = 48, high: int = 84) -> List[int]:
        """Trả về các nốt kế tiếp hợp lệ trong đồ thị nhạc lý."""
        lo = max(low, prev_pitch - self.max_leap)
        hi = min(high, prev_pitch + self.max_leap)
        allowed_pcs = self.scale_pcs
        if self.chord_guide is not None and self.chord_guide.strict:
            _, _, chord_pcs = self.chord_guide.chord_at_bar(bar_idx)
            inter = allowed_pcs & chord_pcs
            if inter:
                allowed_pcs = inter
        return [p for p in range(lo, hi + 1) if p % 12 in allowed_pcs]

    def score_transition(self, prev_pitch: int, next_pitch: int,
                         bar_idx: int = 0) -> float:
        """Chấm điểm chuyển tiếp từ prev_pitch → next_pitch."""
        score = 0.0
        leap = abs(next_pitch - prev_pitch)
        if next_pitch % 12 in self.scale_pcs:
            score += 1.5
        else:
            score -= 3.0

        if leap <= 2:
            score += 1.2
        elif leap <= 5:
            score += 0.8
        elif leap > self.max_leap:
            score -= 2.5

        if self.chord_guide is not None:
            _, _, chord_pcs = self.chord_guide.chord_at_bar(bar_idx)
            if next_pitch % 12 in chord_pcs:
                score += 1.0

        if self._recent_pitches[-self.repeat_window:].count(next_pitch) >= 2:
            score -= self.motif_repeat_penalty

        return score

    def record(self, pitch: int):
        self._recent_pitches.append(int(pitch))
        if len(self._recent_pitches) > 64:
            self._recent_pitches = self._recent_pitches[-64:]

    def filter_notes(self, notes: Sequence[NoteTuple],
                     beats_per_bar: float = 4.0) -> List[NoteTuple]:
        """Lọc/nắn chuỗi nốt theo đồ thị nhạc lý (không chồng start=0.0, giới hạn bước nhảy)."""
        if not notes:
            return []
        ordered = sorted(notes, key=lambda n: (n[0], -n[2]))
        out: List[NoteTuple] = []
        last_pitch = ordered[0][2]
        last_start = -1.0

        for s, d, p, v in ordered:
            # Ngăn lỗi nhiều nốt chồng cùng start=0.0 nếu trùng cao độ
            if abs(s - last_start) < 1e-4 and p == last_pitch:
                s = last_start + max(0.25, d * 0.5)

            bar_idx = int(max(0.0, s) // max(1.0, beats_per_bar))
            cands = self.valid_next_pitches(last_pitch, bar_idx=bar_idx)
            if cands and (p not in cands):
                p = max(cands, key=lambda cp: self.score_transition(last_pitch, cp, bar_idx))
            out.append((round(s, 4), max(0.125, float(d)), int(p), int(max(20, min(127, v)))))
            self.record(p)
            last_pitch = p
            last_start = s
        return out


class MotifVariations:
    """#17 Sinh 5-10 biến tấu tự động từ 1 motif ngắn (4-8 nốt), thuần Python."""

    @staticmethod
    def _norm(notes: Sequence[NoteTuple]) -> List[NoteTuple]:
        if not notes:
            return []
        ordered = sorted(notes, key=lambda n: n[0])
        t0 = ordered[0][0]
        return [(round(s - t0, 4), float(d), int(p), int(v)) for s, d, p, v in ordered]

    @classmethod
    def transpose(cls, motif: Sequence[NoteTuple], semitones: int) -> List[NoteTuple]:
        return [(s, d, max(21, min(108, p + semitones)), v) for s, d, p, v in cls._norm(motif)]

    @classmethod
    def invert(cls, motif: Sequence[NoteTuple]) -> List[NoteTuple]:
        norm = cls._norm(motif)
        if not norm:
            return []
        pivot = norm[0][2]
        return [(s, d, max(21, min(108, 2 * pivot - p)), v) for s, d, p, v in norm]

    @classmethod
    def retrograde(cls, motif: Sequence[NoteTuple]) -> List[NoteTuple]:
        norm = cls._norm(motif)
        if not norm:
            return []
        total_end = max(s + d for s, d, _, _ in norm)
        rev = [(round(total_end - (s + d), 4), d, p, v) for s, d, p, v in norm]
        return sorted(rev, key=lambda n: n[0])

    @classmethod
    def augment(cls, motif: Sequence[NoteTuple], factor: float = 1.5) -> List[NoteTuple]:
        return [(round(s * factor, 4), round(d * factor, 4), p, v) for s, d, p, v in cls._norm(motif)]

    @classmethod
    def diminish(cls, motif: Sequence[NoteTuple], factor: float = 0.75) -> List[NoteTuple]:
        return [
            (round(s * factor, 4), max(0.125, round(d * factor, 4)), p, v)
            for s, d, p, v in cls._norm(motif)
        ]

    @classmethod
    def rhythmic_shift(cls, motif: Sequence[NoteTuple], shift_beats: float = 0.5) -> List[NoteTuple]:
        return [(round(s + shift_beats, 4), d, p, v) for s, d, p, v in cls._norm(motif)]

    @classmethod
    def sequence(cls, motif: Sequence[NoteTuple], step_semitones: int = 2) -> List[NoteTuple]:
        norm = cls._norm(motif)
        if not norm:
            return []
        span = max(s + d for s, d, _, _ in norm)
        second = [(round(s + span, 4), d, max(21, min(108, p + step_semitones)), v)
                  for s, d, p, v in norm]
        return norm + second

    @classmethod
    def generate_all(cls, motif: Sequence[NoteTuple], max_variants: int = 8) -> Dict[str, List[NoteTuple]]:
        """Trả về dict {ten_bien_tau: list_note} tối đa max_variants biến tấu."""
        variants = {
            "transpose_up_2": cls.transpose(motif, 2),
            "transpose_down_2": cls.transpose(motif, -2),
            "invert": cls.invert(motif),
            "retrograde": cls.retrograde(motif),
            "augment": cls.augment(motif, 1.5),
            "diminish": cls.diminish(motif, 0.75),
            "rhythmic_shift": cls.rhythmic_shift(motif, 0.5),
            "sequence_up": cls.sequence(motif, 2),
            "transpose_up_5": cls.transpose(motif, 5),
            "transpose_down_5": cls.transpose(motif, -5),
        }
        keys = list(variants.keys())[:max(1, int(max_variants))]
        return {k: variants[k] for k in keys}
