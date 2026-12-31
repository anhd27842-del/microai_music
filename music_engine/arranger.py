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
from .groove_library import GrooveLibrary
from .midi_io import Track
from .mix_assistant import MixAssistant
from .motif_dna import MotifDNA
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
        groove_name = GrooveLibrary.auto_pick(spec)
        groove_cfg = GrooveLibrary.get(groove_name)
        effective_swing = max(float(getattr(spec, "swing", 0.0) or 0.0),
                              float(groove_cfg.get("swing", 0.0)))
        spans = structure.spans
        tracks: List[Track] = []

        # Trích xuất DNA chủ đề để giữ tính thống nhất khi phối/biến tấu
        motif_dna = MotifDNA.extract(melody) if melody else None

        # ---- 1. Giai điệu chính ----
        mel = Track("Melody", INSTRUMENTS.get(inst, 0), 0)
        mel.notes = list(melody)
        # Transition Polish: thêm pickup note dẫn vào section mạnh (chorus/drop)
        mel.notes = cls._add_pickup_notes(mel.notes, harmony, structure, bpb)
        tracks.append(mel)

        # ---- 2. Bè đối ----
        if counter and getattr(spec, "use_counter_melody", True):
            ct = Track("Counter", cls._counter_program(inst), 1)
            ct.notes = list(counter)
            tracks.append(ct)
        elif motif_dna and motif_dna.length >= 4 and getattr(spec, "use_counter_melody", True):
            # Tự sinh bè đối nhẹ từ MotifDNA ở đoạn chorus/bridge nếu chưa có counter
            dna_counter: List[Note] = []
            for span in spans:
                if span.name in ("chorus", "bridge", "variation"):
                    dna_counter.extend(motif_dna.variations_for_section(
                        span.name,
                        start_beat=span.start_beat,
                        root_pitch=motif_dna.root_pitch - 12,
                        max_beats=span.length_beats,
                        occurrence=span.occurrence,
                    ))
            if dna_counter:
                ct = Track("Counter", cls._counter_program(inst), 1)
                ct.notes = [(s, d, p, max(36, int(v * 0.72))) for (s, d, p, v) in dna_counter]
                tracks.append(ct)

        # ---- 3. Đệm hợp âm (theo GrooveLibrary) ----
        comp = Track("Comp", COMP_PROGRAM.get(inst, 0), 2)
        comp.notes = cls._comp_notes(harmony, spans, bpb, energy, style, groove_name=groove_name)
        if getattr(spec, "use_midi_cc", True) and inst in ("piano", "epiano", "organ"):
            comp.cc = cls._sustain_cc(harmony, bpb)
        tracks.append(comp)

        # ---- 4. Bass (ưu tiên harmony.bass, phủ groove khi energy cao/explicit groove) ----
        bass = Track("Bass", INSTRUMENTS.get("bass", 32), 3)
        explicit_groove = bool((getattr(spec, "groove", "") or "").strip())
        if (explicit_groove or energy >= 0.65) and getattr(harmony, "events", None):
            bass.notes = GrooveLibrary.overlay_bass(harmony, groove_name)
        else:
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

        # ---- 7. Trống (theo GrooveLibrary + fill/riser/crash) ----
        if getattr(spec, "use_drums", True) and (energy > 0.42 or explicit_groove):
            drums = Track("Drums", 0, 9, is_drum=True)
            drums.notes = cls._drum_notes(spans, bpb, style, energy, structure, rng,
                                          groove_name=groove_name)
            tracks.append(drums)

        # ---- 8. Dynamic arc + humanize + swing ----
        for tr in tracks:
            tr.notes = cls._apply_dynamics(tr, structure, is_drum=tr.is_drum)
            if not tr.is_drum:
                tr.notes = RhythmEngine.humanize(
                    tr.notes, timing=0.008, velocity=3, rng=rng, bpb=bpb)
                if effective_swing > 0:
                    tr.notes = RhythmEngine.swing(tr.notes, effective_swing, 0.5)
            tr.notes = T.sort_notes(tr.notes)
            if getattr(spec, "use_midi_cc", True) and not tr.is_drum:
                tr.cc.extend(cls._expression_cc(structure, tr.end_beat))

        tracks = [t for t in tracks if t.notes]

        # ---- 9. Mix Assistant (velocity balance + CC7 volume + CC10 pan + fade) ----
        if getattr(spec, "use_mix_assistant", True) and tracks:
            MixAssistant.apply(
                tracks,
                structure=structure,
                fade_in_beats=min(2.0, bpb * 0.5),
                fade_out_beats=min(4.0, bpb),
                add_cc=bool(getattr(spec, "use_midi_cc", True)),
            )

        return tracks

    # ------------------------------------------------------------------
    @staticmethod
    def _counter_program(inst: str) -> int:
        return 48 if inst in ("piano", "epiano", "guitar", "organ") else 73

    @staticmethod
    def _arp_program(inst: str) -> int:
        return {"piano": 0, "epiano": 5, "guitar": 25, "strings": 46,
                "synth": 81, "pad": 89, "organ": 17}.get(inst, 0)

    # ------------------------------------------------------------------
    @staticmethod
    def _add_pickup_notes(melody: Sequence[Note], harmony, structure,
                          bpb: float) -> List[Note]:
        """Transition Polish: thêm nốt dẫn (pickup) trước khi vào chorus/drop/bridge."""
        out = list(melody)
        if not out or not getattr(structure, "spans", None):
            return out
        existing_onsets = [n[0] for n in out]
        for i in range(1, len(structure.spans)):
            nxt = structure.spans[i]
            if nxt.name not in ("chorus", "drop", "bridge"):
                continue
            target_t = nxt.start_beat
            pickup_t = max(0.0, target_t - 0.5)
            # Chỉ thêm nếu chưa có nốt nào sát vị trí pickup
            if any(abs(o - pickup_t) < 0.35 for o in existing_onsets):
                continue
            chord = harmony.chord_at(target_t) if harmony and hasattr(harmony, "chord_at") else None
            if chord and getattr(chord, "pitches", None):
                root = max(chord.pitches)
                # Leading tone / bước đi nhẹ lên nốt hợp âm
                p = T.iclip(root - 1, 52, 82)
                out.append((round(pickup_t, 4), 0.42, p, 68))
                existing_onsets.append(pickup_t)
        return T.sort_notes(out)

    # ------------------------------------------------------------------
    @classmethod
    def _comp_notes(cls, harmony, spans, bpb, energy, style,
                    groove_name: str = "pop_straight") -> List[Note]:
        out: List[Note] = []
        for ev in harmony.events:
            tex = SECTION_TEXTURE.get(ev.section, SECTION_TEXTURE["verse"])
            mode = tex.get("comp", "sustain")
            vel = 52 if ev.section in ("intro", "outro", "break") else 60
            if ev.section in ("chorus", "drop"):
                vel = 66
            out.extend(GrooveLibrary.render_comp_event(
                groove_name, ev.start, ev.dur, ev.pitches, vel, override_mode=mode))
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
    def _drum_notes(cls, spans, bpb, style, energy, structure, rng,
                    groove_name: str = "pop_straight") -> List[Note]:
        out: List[Note] = []
        for span in spans:
            tex = SECTION_TEXTURE.get(span.name, {})
            if not tex.get("drums", False):
                continue
            bars = span.bars
            heavy = span.name in ("chorus", "drop", "variation")
            use_groove = "edm_four_on_floor" if (style == "edm" or span.name == "drop") else groove_name
            for bar in range(bars):
                base = span.start_beat + bar * bpb
                out.extend(GrooveLibrary.render_drum_bar(
                    use_groove, base, bpb=bpb, heavy=heavy, bar_idx=bar))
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