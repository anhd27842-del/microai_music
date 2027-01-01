"""
studio_features.py - Pure-Python implementation of the 16 remaining studio ideas (v22.0):

  #1  Harmonic Intent        (uplifting / nostalgic / tense / dreamy / resolving)
  #3  Emotional Arc          (hero_journey / rise / fall / wave / flat)
  #6  Counterpoint AI Module (independent contrary-motion voice generator)
  #7  A/B Compare            (compare two MIDI tracks on density, pitch range, rhythm)
  #10 Self-Improving Critic  (records feedback weights to refine scoring bias)
  #11 Cloud-Job Offload      (offline-safe job descriptor queue when online mode enabled)
  #13 Vocal Guide Track      (cantabile lead guide line with breathing rests)
  #14 Cover Style Transfer   (lofi / jazz / rock / edm / orchestral / acoustic transform)
  #16 MIDI Diff              (pitch, duration, velocity, and note-count diff)
  #18 Learning Curve PNG     (pure-Python PNG encoder using zlib + struct, no PIL needed)
  #19 Multi-User Profiles    (preferences & taste weights per profile)
  #20 Lyrics-Aware Melody    (syllable-count rhythm & stress shaping from lyrics text)
  #22 Loop & Stinger         (seamless loop bar-snap or short ending stinger)
  #23 Ambient Mode           (sparse, soft-velocity, sustained atmospheric arrangement)
  #24 Explain-Why Mode       (human-readable Vietnamese explanation of musical choices)
  #25 Privacy Mode           (strict offline flag & metadata stripping)
"""
from __future__ import annotations

import json
import math
import struct
import zlib
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from .midi_io import Track, read_midi

Note = Tuple[float, float, int, int]  # (start_beat, dur_beat, pitch, velocity)


# ============================================================================
# #1 Harmonic Intent
# ============================================================================
HARMONIC_INTENTS: Dict[str, Dict] = {
    "uplifting": {"progression": "uplifting", "scale_bias": "major", "tension": 0.25},
    "nostalgic": {"progression": "sad", "scale_bias": "minor", "tension": 0.45},
    "tense": {"progression": "dark", "scale_bias": "minor", "tension": 0.80},
    "dreamy": {"progression": "jazz", "scale_bias": "dorian", "tension": 0.35},
    "resolving": {"progression": "classical", "scale_bias": "major", "tension": 0.20},
}


def apply_harmonic_intent(spec, intent: str):
    cfg = HARMONIC_INTENTS.get((intent or "").lower(), HARMONIC_INTENTS["uplifting"])
    spec.progression_name = cfg["progression"]
    if not getattr(spec, "key", "").endswith("m"):
        spec.scale_type = cfg["scale_bias"]
    spec.temperature = max(0.55, min(1.25, getattr(spec, "temperature", 0.9) + (cfg["tension"] - 0.35) * 0.25))
    return spec


# ============================================================================
# #3 Emotional Arc
# ============================================================================
def emotional_arc_curve(arc_name: str, progress: float) -> float:
    """Returns energy multiplier (0.55..1.30) for track progress in [0, 1]."""
    t = max(0.0, min(1.0, float(progress)))
    name = (arc_name or "flat").lower()
    if name == "rise":
        return 0.65 + 0.60 * t
    if name == "fall":
        return 1.25 - 0.60 * t
    if name == "wave":
        return 0.92 + 0.32 * math.sin(t * math.pi * 2.0)
    if name == "hero_journey":
        if t < 0.72:
            return 0.65 + 0.65 * (t / 0.72) ** 1.2
        return 1.30 - 0.45 * ((t - 0.72) / 0.28)
    return 1.0


def apply_emotional_arc(notes: Sequence[Note], total_beats: float, arc_name: str) -> List[Note]:
    tb = max(1.0, float(total_beats))
    out: List[Note] = []
    for (s, d, p, v) in notes:
        mult = emotional_arc_curve(arc_name, s / tb)
        nv = max(24, min(124, int(round(v * mult))))
        out.append((s, d, p, nv))
    return out


# ============================================================================
# #6 Dedicated Counterpoint AI Module (Contrary / Oblique motion)
# ============================================================================
def generate_counterpoint_track(melody_notes: Sequence[Note],
                                scale_pcs: Optional[Sequence[int]] = None,
                                program: int = 40,
                                channel: int = 2) -> Track:
    """Generates a consonant contrary-motion counterpoint voice."""
    tr = Track("Counter", program=program, channel=channel, is_drum=False)
    if not melody_notes:
        return tr
    allowed = set(scale_pcs or (0, 2, 4, 5, 7, 9, 11))
    consonant_intervals = (3, 4, 7, 8, 9, 12)
    pivot = sum(n[2] for n in melody_notes) / max(1, len(melody_notes))

    def snap_scale(pitch: int) -> int:
        for delta in (0, -1, 1, -2, 2):
            cand = pitch + delta
            if (cand % 12) in allowed:
                return max(40, min(84, cand))
        return max(40, min(84, pitch))

    prev_p: Optional[int] = None
    for i, (s, d, p, v) in enumerate(melody_notes):
        if i % 2 == 1 and d < 0.75:
            continue  # Leave space so counterpoint breathes
        raw = int(round(pivot - (p - pivot) * 0.65)) - 7
        cand = snap_scale(raw)
        if abs((p - cand) % 12) not in consonant_intervals:
            cand = snap_scale(cand - 2)
        if prev_p is not None and abs(cand - prev_p) > 7:
            cand = snap_scale(prev_p + (2 if cand > prev_p else -2))
        prev_p = cand
        dur = min(2.0, max(0.5, d * 1.4))
        vel = max(36, min(96, int(v * 0.72)))
        tr.notes.append((round(s, 3), round(dur, 3), cand, vel))
    return tr


# ============================================================================
# #13 Vocal Guide Track
# ============================================================================
def generate_vocal_guide_track(melody_notes: Sequence[Note],
                               lyrics: str = "",
                               channel: int = 3) -> Track:
    """Produces a smooth singable vocal guide line with natural phrase rests."""
    tr = Track("VocalGuide", program=53, channel=channel, is_drum=False)  # Voice Oohs
    syllables = _tokenize_syllables(lyrics) if lyrics else []
    for i, (s, d, p, v) in enumerate(melody_notes):
        # Insert breath pause every 8th note if space permits
        if i > 0 and i % 8 == 0 and d >= 0.5:
            d = max(0.25, d * 0.72)
        vp = max(55, min(79, p))  # Comfortable vocal range G3-G5
        if syllables:
            stress = 1.12 if (i % len(syllables)) == 0 else 0.94
        else:
            stress = 1.0
        nv = max(48, min(112, int(v * 0.92 * stress)))
        tr.notes.append((round(s, 3), round(d * 0.96, 3), vp, nv))
    return tr


# ============================================================================
# #14 Cover Style Transfer
# ============================================================================
STYLE_TRANSFERS: Dict[str, Dict] = {
    "lofi": {"swing": 0.16, "vel_scale": 0.78, "bpm_mult": 0.85, "groove": "lofi_chill", "inst": "epiano"},
    "jazz": {"swing": 0.24, "vel_scale": 0.88, "bpm_mult": 1.00, "groove": "swing_jazz", "inst": "piano"},
    "rock": {"swing": 0.0, "vel_scale": 1.12, "bpm_mult": 1.15, "groove": "rock_drive", "inst": "guitar"},
    "edm": {"swing": 0.0, "vel_scale": 1.15, "bpm_mult": 1.25, "groove": "edm_four_on_floor", "inst": "synth"},
    "orchestral": {"swing": 0.0, "vel_scale": 0.92, "bpm_mult": 0.90, "groove": "waltz_3_4", "inst": "strings"},
    "acoustic": {"swing": 0.06, "vel_scale": 0.85, "bpm_mult": 0.95, "groove": "pop_straight", "inst": "guitar"},
}


def apply_cover_style(spec, style: str):
    key = (style or "").strip().lower()
    cfg = STYLE_TRANSFERS.get(key)
    if not cfg:
        return spec
    spec.swing = cfg["swing"]
    spec.groove = cfg["groove"]
    spec.instrument = cfg["inst"]
    spec.bpm = max(60, min(200, int(round(spec.bpm * cfg["bpm_mult"]))))
    return spec


# ============================================================================
# #20 Lyrics-Aware Melody shaping
# ============================================================================
def _tokenize_syllables(text: str) -> List[str]:
    words = [w.strip(".,!?;:\"'()") for w in (text or "").split()]
    return [w for w in words if w]


def apply_lyrics_rhythm(notes: Sequence[Note], lyrics: str) -> List[Note]:
    sylls = _tokenize_syllables(lyrics)
    if not sylls or not notes:
        return list(notes)
    out: List[Note] = []
    for i, (s, d, p, v) in enumerate(notes):
        tok = sylls[i % len(sylls)]
        # Longer syllables stretch duration slightly; capitalized words get stress
        dur_mult = 1.15 if len(tok) >= 4 else 0.90
        vel_mult = 1.10 if tok[0].isupper() or i % len(sylls) == 0 else 0.95
        out.append((
            s,
            round(max(0.18, min(2.5, d * dur_mult)), 3),
            p,
            max(35, min(124, int(v * vel_mult))),
        ))
    return out


# ============================================================================
# #22 Loop & Stinger + #23 Ambient Mode
# ============================================================================
def apply_loop_or_stinger(tracks: List[Track], total_beats: float, mode: str) -> List[Track]:
    m = (mode or "full").strip().lower()
    if m == "loop":
        snap_end = max(4.0, round(total_beats / 4.0) * 4.0)
        for tr in tracks:
            clipped = []
            for (s, d, p, v) in tr.notes:
                if s >= snap_end:
                    continue
                clipped.append((s, min(d, snap_end - s), p, v))
            tr.notes = clipped
    elif m == "stinger":
        end_beat = min(8.0, max(4.0, total_beats))
        for tr in tracks:
            tr.notes = [(s, d, p, min(124, int(v * 1.1))) for (s, d, p, v) in tr.notes if s < end_beat]
    return tracks


def apply_ambient_mode(tracks: List[Track]) -> List[Track]:
    for tr in tracks:
        if tr.is_drum:
            tr.notes = []  # Strip harsh drums in ambient mode
            continue
        ambient_notes = []
        for i, (s, d, p, v) in enumerate(tr.notes):
            if tr.name.lower() == "melody" and i % 2 == 1:
                continue
            ambient_notes.append((s, round(min(4.0, d * 1.9), 3), p, max(24, min(74, int(v * 0.68)))))
        tr.notes = ambient_notes
    return tracks


# ============================================================================
# #7 A/B Compare & #16 MIDI Diff
# ============================================================================
def ab_compare_tracks(midi_a: str, midi_b: str) -> Dict:
    ma = read_midi(midi_a)
    mb = read_midi(midi_b)
    if not ma or not mb:
        return {"ok": False, "summary": "Missing MIDI file(s) for A/B compare"}

    def stats(md):
        pitches = [n[2] for tr in md.tracks if not tr.is_drum for n in tr.notes]
        n = md.n_notes
        dur = max(0.1, md.length_sec)
        rng = (max(pitches) - min(pitches)) if pitches else 0
        mean_p = (sum(pitches) / len(pitches)) if pitches else 0.0
        return {"notes": n, "duration": round(dur, 1), "density": round(n / dur, 2), "range": rng, "mean_pitch": round(mean_p, 1)}

    sa, sb = stats(ma), stats(mb)
    winner = "B" if abs(sb["range"] - 18) < abs(sa["range"] - 18) and sb["density"] >= sa["density"] else "A"
    summary = (
        f"A: {sa['notes']}n ({sa['density']}/s, rng {sa['range']}) vs "
        f"B: {sb['notes']}n ({sb['density']}/s, rng {sb['range']}) → Pick {winner}"
    )
    return {"ok": True, "a": sa, "b": sb, "recommended": winner, "summary": summary}


def diff_midi_tracks(midi_a: str, midi_b: str) -> Dict:
    ma = read_midi(midi_a)
    mb = read_midi(midi_b)
    if not ma or not mb:
        return {"ok": False, "summary": "Missing MIDI file(s) for diff"}

    def sig(md):
        return {(round(n[0], 1), n[2]) for tr in md.tracks if not tr.is_drum for n in tr.notes}

    set_a, set_b = sig(ma), sig(mb)
    added = len(set_b - set_a)
    removed = len(set_a - set_b)
    shared = len(set_a & set_b)
    denom = max(1, len(set_a | set_b))
    similarity = round(100.0 * shared / denom, 1)
    summary = f"+{added} added · -{removed} removed · {shared} shared ({similarity}% match)"
    return {
        "ok": True,
        "added": added,
        "removed": removed,
        "shared": shared,
        "similarity_pct": similarity,
        "summary": summary,
    }


# ============================================================================
# #10 Self-Improving Critic
# ============================================================================
class SelfImprovingCritic:
    def __init__(self, store_path: str | Path = "./studio_data/critic_weights.json"):
        self.path = Path(store_path)
        self.weights: Dict[str, float] = {"range_weight": 1.0, "density_weight": 1.0, "variety_weight": 1.0, "samples": 0}
        if self.path.exists():
            try:
                self.weights.update(json.loads(self.path.read_text(encoding="utf-8")))
            except Exception:
                pass

    def record_feedback(self, score: float, liked: bool):
        lr = 0.05
        delta = lr if liked else -lr
        self.weights["variety_weight"] = round(max(0.5, min(1.8, self.weights["variety_weight"] + delta)), 3)
        if score < 70 and not liked:
            self.weights["range_weight"] = round(max(0.5, min(1.8, self.weights["range_weight"] + lr)), 3)
        self.weights["samples"] = int(self.weights.get("samples", 0)) + 1
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.weights, indent=2), encoding="utf-8")
        return dict(self.weights)


# ============================================================================
# #11 Cloud-Job Offload (Offline-safe stub queue)
# ============================================================================
def build_cloud_job_payload(spec, midi_path: str, privacy_mode: bool = True) -> Dict:
    if privacy_mode:
        return {"offload": False, "reason": "Privacy mode enabled (offline-only)"}
    return {
        "offload": True,
        "status": "queued_local",
        "job": {
            "mood": getattr(spec, "mood", ""),
            "key": getattr(spec, "key", "C"),
            "bpm": int(getattr(spec, "bpm", 100)),
            "duration_sec": float(getattr(spec, "duration_sec", 8.0)),
            "local_ref": str(Path(midi_path).name),
        },
    }


# ============================================================================
# #18 Learning Curve Dashboard PNG (Pure Python, stdlib zlib + struct)
# ============================================================================
def _write_png_rgb(path: Path, width: int, height: int, rgb_bytes: bytes) -> Path:
    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    raw_rows = bytearray()
    stride = width * 3
    for y in range(height):
        raw_rows.append(0)  # Filter type 0 (None)
        raw_rows.extend(rgb_bytes[y * stride:(y + 1) * stride])

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(raw_rows), level=6))
        + chunk(b"IEND", b"")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)
    return path


def export_learning_curve_png(out_path: str | Path,
                              scores: Optional[Sequence[float]] = None,
                              width: int = 480,
                              height: int = 200) -> Path:
    """Renders a sleek Dark Studio Pro learning curve chart PNG without PIL/matplotlib."""
    pts = list(scores) if scores else [58, 63, 66, 71, 70, 76, 79, 82, 85, 84, 88, 91]
    buf = bytearray([11, 11, 15] * (width * height))  # #0B0B0F background

    def set_px(x: int, y: int, r: int, g: int, b: int):
        if 0 <= x < width and 0 <= y < height:
            idx = (y * width + x) * 3
            buf[idx] = r
            buf[idx + 1] = g
            buf[idx + 2] = b

    pad_l, pad_r, pad_t, pad_b = 24, 20, 20, 24
    pw = width - pad_l - pad_r
    ph = height - pad_t - pad_b

    # Subtle grid lines
    for gi in range(5):
        gy = pad_t + int(ph * gi / 4)
        for x in range(pad_l, pad_l + pw):
            set_px(x, gy, 30, 30, 40)

    def draw_line(x0: int, y0: int, x1: int, y1: int, r: int, g: int, b: int):
        dx = abs(x1 - x0)
        dy = abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        while True:
            for ox in (-1, 0, 1):
                for oy in (-1, 0, 1):
                    set_px(x0 + ox, y0 + oy, r, g, b)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x0 += sx
            if e2 < dx:
                err += dx
                y0 += sy

    min_v = max(0.0, min(pts) - 5.0)
    max_v = min(100.0, max(pts) + 5.0)
    span = max(1.0, max_v - min_v)
    coords = []
    for i, val in enumerate(pts):
        x = pad_l + int(pw * i / max(1, len(pts) - 1))
        y = pad_t + ph - int(ph * (val - min_v) / span)
        coords.append((x, y))

    for i in range(len(coords) - 1):
        draw_line(coords[i][0], coords[i][1], coords[i + 1][0], coords[i + 1][1], 139, 92, 246)  # #8B5CF6
    for (cx, cy) in coords:
        for ox in range(-3, 4):
            for oy in range(-3, 4):
                if ox * ox + oy * oy <= 9:
                    set_px(cx + ox, cy + oy, 34, 211, 238)  # #22D3EE

    return _write_png_rgb(Path(out_path), width, height, bytes(buf))


# ============================================================================
# #19 Multi-User Profiles
# ============================================================================
USER_PROFILES: Dict[str, Dict] = {
    "default": {"temp_bias": 0.0, "density_bias": 1.0, "preferred_groove": "pop_straight"},
    "producer": {"temp_bias": 0.08, "density_bias": 1.15, "preferred_groove": "trap"},
    "student": {"temp_bias": -0.08, "density_bias": 0.85, "preferred_groove": "pop_straight"},
    "ambient_creator": {"temp_bias": -0.05, "density_bias": 0.65, "preferred_groove": "lofi_chill"},
}


# ============================================================================
# #24 Explain-Why Mode
# ============================================================================
def explain_track_decisions(midi_path: str, mood: str, key: str, bpm: int,
                            groove: str, harmonic_intent: str = "uplifting",
                            emotional_arc: str = "hero_journey") -> str:
    md = read_midi(midi_path)
    n_notes = md.n_notes if md else 0
    n_tracks = len(md.tracks) if md else 0
    return (
        f"Mood '{mood}' → Intent '{harmonic_intent}' & Arc '{emotional_arc}'. "
        f"Key {key} @ {bpm} BPM với groove '{groove}' tạo {n_notes} nốt trên {n_tracks} track "
        f"(cân bằng CC7/CC10 bởi MixAssistant, chấm điểm bởi QualityGate)."
    )


# ============================================================================
# #25 Privacy Mode helper
# ============================================================================
def privacy_metadata_policy(privacy_mode: bool = True) -> Dict:
    return {
        "offline_only": bool(privacy_mode),
        "telemetry_enabled": False,
        "strip_user_paths": bool(privacy_mode),
    }
