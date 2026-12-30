"""
arranger.py - LỚP CHỐNG NHẠC "TRƠ TRUI" (một bè, không trống, không lớp nền).

Bản cũ có LayerEngine/GrooveEngine/DynamicEngine/SECTION_LAYERS nhưng
KHÔNG BAO GIỜ được gọi trong pipeline ⇒ nhạc xuất ra chỉ có 1 track,
không trống, không arp, không pad, không đối bè, không dynamic.

Arranger nối tất cả lại thành bản phối đa track thật:
  melody / counter / comp (đệm) / bass / arp / pad / drums(GM ch9)
  + dynamic arc theo section + fill/riser/crash + sustain & expression CC
  + humanize/swing có seed.
"""
from __future__ import annotations

import random
from typing import Dict, List, Optional, Sequence, Tuple

from . import theory as T
from .constants import GM_DRUMS, INSTRUMENTS, SECTION_TEXTURE
from .midi_io import Track
from .rhythm_engine import RhythmEngine
from .theory import Note

COMP_PROGRAM = {"piano": 0, "epiano": 4, "strings": 48, "synth": 81,
                "pad": 89, "guitar": 25, "bass": 33, "organ": 17}


class Arranger:
    # ------------------------------------------------------------------
    @classmethod
    def build(cls, spec, melody: Sequence[Note], harmony, structure,
              counter: Optional[Sequence[Note]] = None,
              rng: Optional[random.Random] = None) -> List[Track]:
        rng = rng or random.Random(getattr(spec, "seed", 0) or 0)
        bpb = float(getattr(spec, "beats_per_bar", 4.0))
        energy = float(getattr(spec, "energy", 0.5))
        style = getattr(spec, "structure", "pop")
        inst = getattr(spec, "instrument", "piano")
        spans = structure.spans
        tracks: List[Track] = []

        # ---- 1. Giai điệu chính ----
        mel = Track("Melody", INSTRUMENTS.get(inst, 0), 0)
        mel.notes = list(melody)
        tracks.append(mel)

        # ---- 2. Bè đối ----
        if counter and getattr(spec, "use_counter_melody", True):
            ct = Track("Counter", cls._counter_program(inst), 1)
            ct.notes = list(counter)
            tracks.append(ct)

        # ---- 3. Đệm hợp âm ----
        comp = Track("Comp", COMP_PROGRAM.get(inst, 0), 2)
        comp.notes = cls._comp_notes(harmony, spans, bpb, energy, style)
        if getattr(spec, "use_midi_cc", True) and inst in ("piano", "epiano", "organ"):
            comp.cc = cls._sustain_cc(harmony, bpb)
        tracks.append(comp)

        # ---- 4. Bass ----
        bass = Track("Bass", INSTRUMENTS.get("bass", 32), 3)
        bass.notes = list(harmony.bass)
        tracks.append(bass)

        # ---- 5. Arpeggio ----
        arp_notes = cls._arp_notes(harmony, spans, bpb, energy)
        if arp_notes:
            arp = Track("Arp", cls._arp_program(inst), 4)
            arp.notes = arp_notes
            tracks.append(arp)

        # ---- 6. Pad nền ----
        pad_notes = cls._pad_notes(harmony, spans)
        if pad_notes:
            pad = Track("Pad", INSTRUMENTS.get("pad", 88), 5)
            pad.notes = pad_notes
            tracks.append(pad)

        # ---- 7. Trống ----
        if getattr(spec, "use_drums", True) and energy > 0.42:
            drums = Track("Drums", 0, 9, is_drum=True)
            drums.notes = cls._drum_notes(spans, bpb, style, energy, structure, rng)
            tracks.append(drums)

        # ---- 8. Dynamic arc + humanize ----
        for tr in tracks:
            tr.notes = cls._apply_dynamics(tr, structure, is_drum=tr.is_drum)
            if not tr.is_drum:
                tr.notes = RhythmEngine.humanize(
                    tr.notes, timing=0.008, velocity=3, rng=rng, bpb=bpb)
                if getattr(spec, "swing", 0.0) > 0:
                    tr.notes = RhythmEngine.swing(tr.notes, spec.swing, 0.5)
            tr.notes = T.sort_notes(tr.notes)
            if getattr(spec, "use_midi_cc", True) and not tr.is_drum:
                tr.cc.extend(cls._expression_cc(structure, tr.end_beat))
        return [t for t in tracks if t.notes]

    # ------------------------------------------------------------------
    @staticmethod
    def _counter_program(inst: str) -> int:
        return 48 if inst in ("piano", "epiano", "guitar", "organ") else 73

    @staticmethod
    def _arp_program(inst: str) -> int:
        return {"piano": 0, "epiano": 5, "guitar": 25, "strings": 46,
                "synth": 81, "pad": 89, "organ": 17}.get(inst, 0)

    # ------------------------------------------------------------------
    @classmethod
    def _comp_notes(cls, harmony, spans, bpb, energy, style) -> List[Note]:
        out: List[Note] = []
        for ev in harmony.events:
            tex = SECTION_TEXTURE.get(ev.section, SECTION_TEXTURE["verse"])
            mode = tex.get("comp", "sustain")
            vel = 52 if ev.section in ("intro", "outro", "break") else 60
            if ev.section in ("chorus", "drop"):
                vel = 66
            if mode == "sustain":
                for p in ev.pitches:
                    out.append((ev.start, ev.dur * 0.96, p, vel))
            elif mode == "pulse":
                steps = max(1, int(round(ev.dur / 0.5)))
                for k in range(steps):
                    v = int(vel * (1.0 if k % 2 == 0 else 0.78))
                    for p in ev.pitches:
                        out.append((ev.start + k * 0.5, 0.42, p, v))
            else:  # stab
                for off in (0.0, 0.75, 1.5, 2.5, 3.25):
                    if off >= ev.dur:
                        continue
                    for p in ev.pitches:
                        out.append((ev.start + off, 0.3, p, int(vel * 1.05)))
        return T.sort_notes(out)

    # ------------------------------------------------------------------
    @classmethod
    def _arp_notes(cls, harmony, spans, bpb, energy) -> List[Note]:
        out: List[Note] = []
        sub = 0.25 if energy > 0.65 else 0.5
        for ev in harmony.events:
            if not SECTION_TEXTURE.get(ev.section, {}).get("arp", False):
                continue
            tones = sorted(ev.pitches)
            pattern = tones + [tones[0] + 12] + list(reversed(tones[1:]))
            steps = max(1, int(round(ev.dur / sub)))
            for k in range(steps):
                p = pattern[k % len(pattern)]
                p = T.iclip(p, 55, 96)
                out.append((ev.start + k * sub, sub * 0.85, p,
                            44 if k % 2 else 52))
        return T.sort_notes(out)

    # ------------------------------------------------------------------
    @classmethod
    def _pad_notes(cls, harmony, spans) -> List[Note]:
        out: List[Note] = []
        for ev in harmony.events:
            if not SECTION_TEXTURE.get(ev.section, {}).get("pad", False):
                continue
            root = min(ev.pitches)
            for p in (root - 12, root - 5):
                out.append((ev.start, ev.dur * 1.02, T.iclip(p, 36, 72), 34))
        return T.sort_notes(out)

    # ------------------------------------------------------------------
    @classmethod
    def _drum_notes(cls, spans, bpb, style, energy, structure, rng) -> List[Note]:
        out: List[Note] = []
        K, S, H, OH = (GM_DRUMS["kick"], GM_DRUMS["snare"],
                       GM_DRUMS["hat_closed"], GM_DRUMS["hat_open"])
        for span in spans:
            tex = SECTION_TEXTURE.get(span.name, {})
            if not tex.get("drums", False):
                continue
            bars = span.bars
            heavy = span.name in ("chorus", "drop", "variation")
            for bar in range(bars):
                base = span.start_beat + bar * bpb
                # kick
                kicks = [0.0, 2.0] if not heavy else [0.0, 1.5, 2.0, 3.5]
                if style == "edm" or span.name == "drop":
                    kicks = [0.0, 1.0, 2.0, 3.0]
                for off in kicks:
                    out.append((base + off, 0.25, K, 108 if heavy else 96))
                # snare/clap backbeat
                for off in (1.0, 3.0):
                    out.append((base + off, 0.25, S, 96 if heavy else 84))
                # hats
                sub = 0.25 if (heavy or energy > 0.75) else 0.5
                k = 0
                while k * sub < bpb - 1e-6:
                    off = k * sub
                    accent = 1.0 if abs(off % 1.0) < 1e-6 else 0.72
                    pitch = OH if (heavy and abs(off - 3.5) < 1e-6) else H
                    out.append((base + off, sub * 0.6, pitch,
                                T.iclip(70 * accent, 30, 110)))
                    k += 1
                # open hat / ride màu ở đoạn cao
                if heavy and bar % 2 == 1:
                    out.append((base + 3.75, 0.25, GM_DRUMS["ride"], 62))
        # fill / crash / riser theo điểm chuyển đoạn
        from .structure_engine import StructureEngine
        for evt in StructureEngine.transition_events(structure, None):
            b = evt["beat"]
            kind = evt["kind"]
            if kind == "crash":
                out.append((b, 1.0, GM_DRUMS["crash"], 104))
            elif kind == "fill":
                for k in range(4):
                    out.append((b + k * 0.125, 0.12,
                                GM_DRUMS["tom_mid"] if k % 2 else GM_DRUMS["snare"],
                                82 + k * 6))
            elif kind == "riser":
                for k in range(8):
                    out.append((b + k * 0.0625, 0.06, GM_DRUMS["shaker"],
                                50 + k * 5))
            elif kind == "final_cadence":
                out.append((b, 1.5, GM_DRUMS["crash"], 92))
        return T.sort_notes(out)

    # ------------------------------------------------------------------
    @classmethod
    def _apply_dynamics(cls, track: Track, structure, is_drum=False) -> List[Note]:
        out: List[Note] = []
        base_factor = 0.85 if is_drum else 1.0
        for (s, d, p, v) in track.notes:
            dyn = structure.dynamic_at(s)
            factor = (0.62 + 0.52 * dyn) * base_factor
            out.append((s, d, p, T.iclip(v * factor, 24, 127)))
        return out

    # ------------------------------------------------------------------
    @staticmethod
    def _sustain_cc(harmony, bpb) -> List[Tuple[float, int, int]]:
        cc: List[Tuple[float, int, int]] = []
        for ev in harmony.events:
            cc.append((max(0.0, ev.start - 0.02), 64, 0))
            cc.append((ev.start + 0.02, 64, 127))
            cc.append((max(0.0, ev.end - 0.05), 64, 0))
        return sorted(cc, key=lambda c: c[0])

    @staticmethod
    def _expression_cc(structure, end_beat: float) -> List[Tuple[float, int, int]]:
        cc = []
        step = max(1.0, structure.beats_per_bar / 2)
        t = 0.0
        while t <= end_beat:
            cc.append((t, 11, T.iclip(58 + 62 * structure.dynamic_at(t), 30, 127)))
            t += step
        return cc