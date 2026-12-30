"""
theory.py - Nền tảng nhạc lý thuần Python (KHÔNG phụ thuộc numpy/torch).

Đây là "bộ não nhạc lý" dùng chung cho mọi lớp chống nhạc dở:
  - Thang âm, hợp âm diatonic đúng điệu (major/minor/modal)
  - Suy luận tông thật của giai điệu (Krumhansl-Schmuckler)
  - Đo độ thuận tai (consonance) giữa nốt giai điệu và hợp âm nền
  - Lượng tử hoá theo lưới nhạc, khoảng cách quãng, helper an toàn

Mọi hàm đều thuần Python để pipeline chạy được cả khi thiếu numpy/mido.
"""
from __future__ import annotations

import math
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

Note = Tuple[float, float, int, int]  # (start_beat, dur_beat, pitch, velocity)

# ---------------------------------------------------------------------------
# Thang âm
# ---------------------------------------------------------------------------
SCALES: Dict[str, List[int]] = {
    "major": [0, 2, 4, 5, 7, 9, 11],
    "minor": [0, 2, 3, 5, 7, 8, 10],
    "harmonic_minor": [0, 2, 3, 5, 7, 8, 11],
    "melodic_minor": [0, 2, 3, 5, 7, 9, 11],
    "dorian": [0, 2, 3, 5, 7, 9, 10],
    "phrygian": [0, 1, 3, 5, 7, 8, 10],
    "lydian": [0, 2, 4, 6, 7, 9, 11],
    "mixolydian": [0, 2, 4, 5, 7, 9, 10],
    "pentatonic_major": [0, 2, 4, 7, 9],
    "pentatonic_minor": [0, 3, 5, 7, 10],
    "blues": [0, 3, 5, 6, 7, 10],
}

MINORISH = {"minor", "harmonic_minor", "melodic_minor", "dorian", "phrygian", "blues",
            "pentatonic_minor"}

# Trọng số Krumhansl-Kessler để dò tông
_MAJOR_PROFILE = [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]
_MINOR_PROFILE = [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

# Bậc hợp âm hay dùng (0-index theo bậc thang âm): I=0, ii=1, iii=2, IV=3, V=4, vi=5, vii=6
PROGRESSION_DEGREES: Dict[str, List[int]] = {
    "uplifting": [0, 4, 5, 3],       # I - V - vi - IV
    "sad": [0, 5, 3, 4],             # i - VI - iv - v
    "epic": [0, 4, 3, 0],            # I - V - IV - I
    "dark": [0, 5, 1, 4],            # i - VI - ii° - v
    "jazz": [1, 4, 0, 0],            # ii - V - I - I
    "blues": [0, 0, 3, 4],           # I - I - IV - V
    "edm": [5, 3, 0, 4],             # vi - IV - I - V
    "classical": [0, 3, 4, 0],       # I - IV - V - I
    "pop": [0, 4, 5, 3],
    "ballad": [0, 5, 3, 4],
    "canon": [0, 4, 5, 2, 3, 0, 3, 4],
    "andalusian": [0, 6, 5, 4],      # i - VII - VI - V
}

# Hợp âm theo chức năng từng section (bậc 0-index)
SECTION_DEGREES: Dict[str, List[int]] = {
    "intro": [0, 3],
    "verse": [0, 5, 3, 4],
    "build": [3, 4],
    "chorus": [0, 4, 5, 3],
    "drop": [5, 3, 0, 4],
    "break": [0, 3],
    "bridge": [3, 1, 4, 4],
    "theme": [0, 3, 4, 0],
    "variation": [0, 5, 3, 4],
    "coda": [3, 4, 0, 0],
    "outro": [3, 4, 0, 0],
}

CHORD_QUALITY_NAMES = {
    (0, 4, 7): "maj", (0, 3, 7): "min", (0, 3, 6): "dim", (0, 4, 8): "aug",
    (0, 4, 7, 10): "7", (0, 4, 7, 11): "maj7", (0, 3, 7, 10): "m7",
    (0, 3, 6, 10): "m7b5", (0, 5, 7): "sus4", (0, 2, 7): "sus2",
}


# ---------------------------------------------------------------------------
# Helper số học an toàn (thay numpy để chạy mọi môi trường)
# ---------------------------------------------------------------------------
def clip(value, low, high):
    """Kẹp giá trị vào [low, high] - thay np.clip."""
    if value < low:
        return low
    if value > high:
        return high
    return value


def iclip(value, low, high) -> int:
    return int(clip(int(round(value)), low, high))


def mean(values: Sequence[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def stdev(values: Sequence[float]) -> float:
    if len(values) < 2:
        return 0.0
    m = mean(values)
    return math.sqrt(sum((v - m) ** 2 for v in values) / len(values))


def median(values: Sequence[float]) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2.0


def safe_note(s, d, p, v, low_pitch=21, high_pitch=108) -> Note:
    """Chuẩn hoá 1 note về miền hợp lệ, không bao giờ ném lỗi."""
    return (max(0.0, float(s)), max(0.05, float(d)),
            iclip(p, low_pitch, high_pitch), iclip(v, 1, 127))


def sort_notes(notes: Iterable[Note]) -> List[Note]:
    return sorted(notes, key=lambda n: (n[0], n[2]))


def notes_end(notes: Sequence[Note]) -> float:
    return max((s + d for (s, d, _, _) in notes), default=0.0)


# ---------------------------------------------------------------------------
# Thang âm & hợp âm
# ---------------------------------------------------------------------------
def scale_intervals(scale_type: str) -> List[int]:
    return SCALES.get(scale_type, SCALES["major"])


def is_minor(scale_type: str) -> bool:
    return scale_type in MINORISH


def in_scale(pitch: int, root: int, scale_type: str) -> bool:
    return (pitch - root) % 12 in scale_intervals(scale_type)


def scale_pitches(root: int, scale_type: str, low=21, high=108) -> List[int]:
    ivs = scale_intervals(scale_type)
    out = []
    for p in range(low, high + 1):
        if (p - root) % 12 in ivs:
            out.append(p)
    return out


def nearest_scale_pitch(pitch: int, root: int, scale_type: str,
                        low=21, high=108, prefer_dir=0) -> int:
    """Nốt trong thang âm gần nhất. prefer_dir: -1 ưu tiên xuống, +1 ưu tiên lên."""
    if in_scale(pitch, root, scale_type):
        return iclip(pitch, low, high)
    best, best_cost = pitch, 1e9
    for cand in range(max(low, pitch - 6), min(high, pitch + 6) + 1):
        if not in_scale(cand, root, scale_type):
            continue
        dist = abs(cand - pitch)
        cost = dist + (0.25 if prefer_dir and (cand - pitch) * prefer_dir < 0 else 0.0)
        if cost < best_cost:
            best_cost, best = cost, cand
    return iclip(best, low, high)


def diatonic_chord(root: int, scale_type: str, degree: int, seventh=False) -> List[int]:
    """
    Hợp âm DIATONIC đúng điệu: xếp chồng quãng 3 theo thang âm.
    Khác bản cũ (cộng offset cố định) - bản cũ tạo A-major trong tông Am ⇒ nghịch tai.
    """
    ivs = scale_intervals(scale_type)
    n = len(ivs)
    steps = [0, 2, 4, 6] if seventh else [0, 2, 4]
    pitches = []
    for st in steps:
        idx = degree + st
        octv, deg = divmod(idx, n)
        pitches.append(root + ivs[deg] + 12 * octv)
    return pitches


def chord_quality(pitches: Sequence[int]) -> str:
    if not pitches:
        return "?"
    pcs = sorted({(p - pitches[0]) % 12 for p in pitches})
    return CHORD_QUALITY_NAMES.get(tuple(pcs), "other")


def chord_root_pitch(chord: Sequence[int]) -> int:
    return min(chord) if chord else 60


def progression_for(name: str, scale_type: str, section: Optional[str] = None) -> List[int]:
    """Chọn vòng bậc hợp âm theo section + điệu tính."""
    if section and section in SECTION_DEGREES:
        degs = list(SECTION_DEGREES[section])
    else:
        degs = list(PROGRESSION_DEGREES.get(name, PROGRESSION_DEGREES["uplifting"]))
    if is_minor(scale_type) and name in ("uplifting", "pop", "epic", "classical"):
        # I-V-vi-IV của major → i-VI-III-VII nghe tự nhiên ở thứ
        degs = [0, 5, 2, 6]
    return degs


def chord_pcs(chord: Sequence[int], root: int) -> List[int]:
    return sorted({(p - root) % 12 for p in chord})


# ---------------------------------------------------------------------------
# Độ thuận tai (consonance) - trái tim của lớp chống nghịch tai
# ---------------------------------------------------------------------------
def consonance(pitch: int, chord: Sequence[int], root: int, scale_type: str,
               strong_beat: bool = False) -> float:
    """
    1.0  = nốt thuộc hợp âm (an toàn tuyệt đối)
    0.75 = nốt thang âm, quãng thuận (2/4/6 hoà)
    0.45 = nốt thang âm nhưng là tension (9/11/13) - chấp nhận ở phách弱
    0.10 = nốt ngoài thang âm nhưng là chromatic hợp lý (leading tone/blue note)
    0.0  = nghịch cứng (minor 2nd với nốt hợp âm) ⇒ phải sửa
    """
    if not chord:
        return 0.75 if in_scale(pitch, root, scale_type) else 0.3
    pcs = {(p - root) % 12 for p in chord}
    pc = (pitch - root) % 12
    if pc in pcs:
        return 1.0
    # nghịch cứng: nửa cung so với bất kỳ nốt hợp âm nào
    clash = any((pc - cp) % 12 in (1, 11) for cp in pcs)
    if clash and strong_beat:
        return 0.0
    if in_scale(pitch, root, scale_type):
        # quãng 2/4/6 so với root hợp âm là màu đẹp
        cr = (min(chord) - root) % 12
        iv = (pc - cr) % 12
        if iv in (2, 5, 9):
            return 0.75
        return 0.45 if not strong_beat else 0.3
    if clash:
        return 0.0
    return 0.15


def nearest_consonant_pitch(pitch: int, chord: Sequence[int], root: int,
                            scale_type: str, low=21, high=108,
                            max_dist=3, allow_scale=True) -> int:
    """Tìm nốt gần nhất vừa thuộc hợp âm (ưu tiên) vừa trong thang âm."""
    if not chord:
        return nearest_scale_pitch(pitch, root, scale_type, low, high)
    best, best_cost = pitch, 1e9
    for cand in range(max(low, pitch - max_dist), min(high, pitch + max_dist) + 1):
        c = consonance(cand, chord, root, scale_type, strong_beat=True)
        if c < 0.7 and not (allow_scale and c >= 0.45):
            continue
        cost = abs(cand - pitch) - c * 1.5
        if cost < best_cost:
            best_cost, best = cost, cand
    if best_cost >= 1e9:
        return nearest_scale_pitch(pitch, root, scale_type, low, high)
    return iclip(best, low, high)


# ---------------------------------------------------------------------------
# Dò tông thật của giai điệu (để hoà âm ĐI THEO nhạc, không ép nhạc theo hoà âm)
# ---------------------------------------------------------------------------
def pitch_class_histogram(notes: Sequence[Note], weighted=True) -> List[float]:
    hist = [0.0] * 12
    for (s, d, p, v) in notes:
        w = (d ** 0.5) * (v / 100.0) if weighted else 1.0
        hist[p % 12] += w
    return hist


def _corr(a: Sequence[float], b: Sequence[float]) -> float:
    ma, mb = mean(a), mean(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    da = math.sqrt(sum((x - ma) ** 2 for x in a))
    db = math.sqrt(sum((y - mb) ** 2 for y in b))
    return num / (da * db) if da > 1e-9 and db > 1e-9 else 0.0


def detect_key(notes: Sequence[Note]) -> Tuple[int, str, float]:
    """
    Trả về (root_pitch_class 0-11, 'major'|'minor', confidence 0..1).
    Dùng khi model sinh nhạc lệch tông so với spec ⇒ hoà âm bám theo nhạc thật.
    """
    if not notes:
        return 0, "major", 0.0
    hist = pitch_class_histogram(notes)
    if sum(hist) <= 0:
        return 0, "major", 0.0
    best = (0, "major", -2.0)
    scores = []
    for tonic in range(12):
        for mode, prof in (("major", _MAJOR_PROFILE), ("minor", _MINOR_PROFILE)):
            rotated = [prof[(i - tonic) % 12] for i in range(12)]
            r = _corr(hist, rotated)
            scores.append(r)
            if r > best[2]:
                best = (tonic, mode, r)
    scores.sort(reverse=True)
    gap = scores[0] - scores[1] if len(scores) > 1 else scores[0]
    conf = clip(0.5 + gap * 2.0 + best[2] * 0.3, 0.0, 1.0)
    return best[0], best[1], round(conf, 3)


def key_alignment(notes: Sequence[Note], root: int, scale_type: str) -> float:
    """Tỉ lệ nốt (theo trọng số thời lượng) nằm trong thang âm khai báo."""
    if not notes:
        return 0.0
    tot = hit = 0.0
    for (s, d, p, v) in notes:
        w = max(0.05, d)
        tot += w
        if in_scale(p, root, scale_type):
            hit += w
    return hit / tot if tot else 0.0


# ---------------------------------------------------------------------------
# Lưới nhịp
# ---------------------------------------------------------------------------
def snap(value: float, grid: float) -> float:
    if grid <= 0:
        return value
    return round(value / grid) * grid


def grid_error(value: float, grid: float) -> float:
    if grid <= 0:
        return 0.0
    r = value / grid
    return abs(r - round(r)) * grid


def on_grid_ratio(notes: Sequence[Note], grid=0.25, tol=0.02) -> float:
    if not notes:
        return 0.0
    return sum(1 for (s, _, _, _) in notes if grid_error(s, grid) <= tol) / len(notes)


def beat_strength(start: float, beats_per_bar=4.0, grid=0.25) -> float:
    """1.0 = phách 1, 0.75 = phách mạnh khác, 0.4 = eighth, 0.15 = 16th lẻ."""
    pos = start % beats_per_bar
    if abs(pos) < 1e-6:
        return 1.0
    if abs(pos - round(pos)) < 1e-6:
        return 0.75 if int(round(pos)) % 2 == 0 else 0.55
    if abs(pos * 2 - round(pos * 2)) < 1e-6:
        return 0.4
    return 0.15


def is_strong_beat(start: float, beats_per_bar=4.0) -> bool:
    return beat_strength(start, beats_per_bar) >= 0.75


# ---------------------------------------------------------------------------
# Quãng & contour
# ---------------------------------------------------------------------------
def intervals(notes: Sequence[Note]) -> List[int]:
    ordered = sort_notes(notes)
    return [ordered[i][2] - ordered[i - 1][2] for i in range(1, len(ordered))]


def contour(notes: Sequence[Note], window=16) -> List[int]:
    ivs = intervals(notes)[:window]
    return [1 if x > 0 else (-1 if x < 0 else 0) for x in ivs]


def contour_similarity(a: Sequence[int], b: Sequence[int]) -> float:
    if not a or not b:
        return 0.0
    m = min(len(a), len(b))
    return sum(1 for i in range(m) if a[i] == b[i]) / m


def leap_ratio(notes: Sequence[Note], threshold=7) -> float:
    ivs = intervals(notes)
    if not ivs:
        return 0.0
    return sum(1 for x in ivs if abs(x) > threshold) / len(ivs)


def step_ratio(notes: Sequence[Note]) -> float:
    ivs = intervals(notes)
    if not ivs:
        return 0.0
    return sum(1 for x in ivs if 1 <= abs(x) <= 2) / len(ivs)


def pitch_range(notes: Sequence[Note]) -> int:
    if not notes:
        return 0
    ps = [p for (_, _, p, _) in notes]
    return max(ps) - min(ps)


def repetition_ratio(notes: Sequence[Note], ngram=4) -> float:
    """Tỉ lệ chuỗi quãng bị lặp lại (đo độ nhàm chán của giai điệu)."""
    ivs = intervals(notes)
    if len(ivs) < ngram * 2:
        return 0.0
    grams = [tuple(ivs[i:i + ngram]) for i in range(len(ivs) - ngram + 1)]
    return 1.0 - len(set(grams)) / len(grams)


def longest_monotone_run(notes: Sequence[Note]) -> int:
    """Số nốt liên tiếp đứng yên 1 cao độ (dấu hiệu nhạc chết)."""
    ordered = sort_notes(notes)
    best = run = 1
    for i in range(1, len(ordered)):
        if ordered[i][2] == ordered[i - 1][2]:
            run += 1
            best = max(best, run)
        else:
            run = 1
    return best if ordered else 0


def max_silence_gap(notes: Sequence[Note]) -> float:
    ordered = sort_notes(notes)
    gap = 0.0
    for i in range(1, len(ordered)):
        prev_end = ordered[i - 1][0] + ordered[i - 1][1]
        gap = max(gap, ordered[i][0] - prev_end)
    return gap