"""
harmony_engine.py - LỚP CHỐNG NGHỊCH TAI / SAI HOÀ ÂM.

Lỗi của bản cũ: PROGRESSIONS cộng offset cố định ([0,4,7]...) lên root nên
tông Am vẫn ra A-MAJOR, F-MAJOR... ⇒ giai điệu thứ đánh trên hợp âm trưởng,
nghe "chỏi" và vô hồn. Bass chỉ là voicing[0]-12 nên bè trầm nhảy loạn.

Lớp mới:
  1. Hợp âm DIATONIC sinh từ thang âm thật (major/minor/modal).
  2. Dò tông thật của giai điệu model sinh ra; nếu lệch spec thì hoà âm
     bám theo giai điệu (thà đúng với nhạc còn hơn đúng với cấu hình).
  3. Vòng hợp âm theo chức năng từng section + cadence (V→I) cuối section.
  4. Voice leading: giữ thế hợp âm trong âm vực đẹp, giảm chuyển động,
     tránh song song quãng 5/8 giữa bass và bè trên.
  5. Bass có pattern theo thể loại + nốt dẫn (approach) về hợp âm kế.
  6. Sửa nốt giai điệu ở phách mạnh về nốt hợp âm (consonance repair).
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from . import theory as T
from .theory import Note


@dataclass
class ChordEvent:
    bar: int
    start: float
    dur: float
    pitches: List[int]
    degree: int
    section: str = "verse"
    quality: str = "maj"
    function: str = "T"  # T / S / D (tonic / subdominant / dominant)

    @property
    def end(self) -> float:
        return self.start + self.dur

    @property
    def root(self) -> int:
        return min(self.pitches) if self.pitches else 60


@dataclass
class ChordPlan:
    root: int = 60
    scale_type: str = "major"
    events: List[ChordEvent] = field(default_factory=list)
    bass: List[Note] = field(default_factory=list)
    detected_key: Tuple[int, str, float] = (0, "major", 0.0)
    notes_log: List[str] = field(default_factory=list)

    def chord_at(self, beat: float) -> Optional[ChordEvent]:
        for ev in self.events:
            if ev.start - 1e-6 <= beat < ev.end - 1e-6:
                return ev
        return self.events[-1] if self.events and beat >= self.events[-1].end else (
            self.events[0] if self.events else None)

    def chord_notes(self, velocity=62) -> List[Note]:
        out: List[Note] = []
        for ev in self.events:
            for p in ev.pitches:
                out.append((ev.start, ev.dur * 0.98, int(p), int(velocity)))
        return T.sort_notes(out)

    @property
    def total_beats(self) -> float:
        return max((e.end for e in self.events), default=0.0)


_FUNCTION_BY_DEGREE = {0: "T", 1: "S", 2: "T", 3: "S", 4: "D", 5: "T", 6: "D"}


class HarmonyEngine:
    """Sinh hoà âm đúng điệu + bè trầm có chủ đích."""

    COMFORT_LOW, COMFORT_HIGH = 48, 79
    BASS_LOW, BASS_HIGH = 28, 52

    # ------------------------------------------------------------------
    @classmethod
    def build_plan(cls, spec, spans=None, melody: Optional[Sequence[Note]] = None,
                   total_bars: Optional[int] = None,
                   rng: Optional[random.Random] = None) -> ChordPlan:
        rng = rng or random.Random(getattr(spec, "seed", 0) or 0)
        root = int(getattr(spec, "root_pitch", 60))
        scale_type = getattr(spec, "scale_type", "major")
        bpb = float(getattr(spec, "beats_per_bar", 4.0))
        log: List[str] = []

        detected = (0, "major", 0.0)
        if melody and getattr(spec, "auto_key", True):
            detected = T.detect_key(melody)
            align = T.key_alignment(melody, root, scale_type)
            d_root_pc, d_mode, conf = detected
            if align < 0.80 and conf >= 0.55:
                # Giai điệu thực tế lệch tông khai báo → đổi hoà âm theo nhạc
                new_scale = scale_type
                if T.is_minor(scale_type) != (d_mode == "minor"):
                    new_scale = "minor" if d_mode == "minor" else "major"
                shift = (d_root_pc - root % 12) % 12
                if shift > 6:
                    shift -= 12
                root = root + shift
                scale_type = new_scale
                log.append(f"Dò tông thật: {T.NOTE_NAMES[d_root_pc]} {d_mode} "
                           f"(tin cậy {conf:.2f}, khớp spec {align*100:.0f}%) "
                           f"→ hoà âm dịch {shift:+d} nửa cung")

        plan = ChordPlan(root=root, scale_type=scale_type, detected_key=detected)
        plan.notes_log = log

        if spans is None:
            from .structure_engine import StructureEngine
            spans = StructureEngine.plan_sections(spec)
        if total_bars is None:
            total_bars = max(1, int(round(max((s.end_beat for s in spans),
                                              default=bpb) / bpb)))

        chords_per_bar = 2 if (getattr(spec, "bpm", 100) <= 72
                               and getattr(spec, "energy", 0.5) < 0.6) else 1
        prev_voicing: Optional[List[int]] = None
        prev_bass: Optional[int] = None

        for span in spans:
            n_bars = max(1, int(round(span.length_beats / bpb)))
            degs = T.progression_for(getattr(spec, "progression_name", "uplifting"),
                                     scale_type, span.name)
            if getattr(spec, "energy", 0.5) > 0.8 and span.name in ("drop", "chorus"):
                degs = T.progression_for("edm", scale_type, span.name)
            seq_len = n_bars * chords_per_bar
            for k in range(seq_len):
                start = span.start_beat + k * (bpb / chords_per_bar)
                dur = bpb / chords_per_bar
                degree = degs[k % len(degs)]
                # Cadence: 2 hợp âm cuối section về D → T
                if k == seq_len - 2 and seq_len >= 3:
                    degree = 4
                elif k == seq_len - 1 and seq_len >= 2:
                    degree = 0 if span.name != "build" else 4
                seventh = (getattr(spec, "progression_name", "") in ("jazz", "blues")
                           or span.name in ("bridge", "break"))
                raw = T.diatonic_chord(root, scale_type, degree, seventh=seventh)
                voicing = cls._voice(raw, prev_voicing)
                prev_voicing = voicing
                ev = ChordEvent(bar=int(start // bpb), start=start, dur=dur,
                                pitches=voicing, degree=degree, section=span.name,
                                quality=T.chord_quality(raw),
                                function=_FUNCTION_BY_DEGREE.get(degree % 7, "T"))
                plan.events.append(ev)

        plan.bass = cls._bass_line(plan, spans, bpb, getattr(spec, "structure", "pop"),
                                   getattr(spec, "energy", 0.5), rng, prev_bass)
        plan.events.sort(key=lambda e: e.start)
        return plan

    # ------------------------------------------------------------------
    @classmethod
    def _voice(cls, raw: Sequence[int], prev: Optional[Sequence[int]]) -> List[int]:
        """Đưa hợp âm về âm vực đẹp, chọn thế đảo ít di chuyển nhất."""
        pcs = sorted({p % 12 for p in raw})
        candidates: List[List[int]] = []
        for inversion in range(len(pcs)):
            ordered = pcs[inversion:] + pcs[:inversion]
            base = []
            cur = cls.COMFORT_LOW
            for pc in ordered:
                p = pc + 12 * ((cur - pc) // 12 + 1)
                while p < cls.COMFORT_LOW:
                    p += 12
                base.append(p)
                cur = p + 1
            if max(base) <= cls.COMFORT_HIGH + 5:
                candidates.append(base)
            shifted = [p + 12 for p in base]
            if max(shifted) <= cls.COMFORT_HIGH:
                candidates.append(shifted)
        if not candidates:
            candidates = [sorted(raw)]
        if prev is None:
            return sorted(min(candidates, key=lambda c: abs(T.mean(c) - 62)))

        def cost(cand):
            c = sum(abs(a - b) for a, b in zip(sorted(cand), sorted(prev)))
            c += abs(T.mean(cand) - T.mean(prev)) * 0.5
            # phạt song song 5/8 giữa bè trầm và bè trên
            if len(cand) >= 2 and len(prev) >= 2:
                i_new = (max(cand) - min(cand)) % 12
                i_old = (max(prev) - min(prev)) % 12
                if i_new == i_old and i_new in (0, 7):
                    c += 3.0
            return c

        return sorted(min(candidates, key=cost))

    # ------------------------------------------------------------------
    @classmethod
    def _bass_line(cls, plan: ChordPlan, spans, bpb: float, style: str,
                   energy: float, rng: random.Random,
                   prev_bass: Optional[int] = None) -> List[Note]:
        bass: List[Note] = []
        events = plan.events
        for i, ev in enumerate(events):
            r = ev.root
            while r > cls.BASS_HIGH:
                r -= 12
            while r < cls.BASS_LOW:
                r += 12
            fifth = r + 7
            octave = r + 12
            nxt = events[i + 1] if i + 1 < len(events) else None
            nxt_root = None
            if nxt:
                nxt_root = nxt.root
                while nxt_root > cls.BASS_HIGH:
                    nxt_root -= 12
                while nxt_root < cls.BASS_LOW:
                    nxt_root += 12

            vel = 82 if ev.section in ("chorus", "drop") else 72
            if ev.section in ("intro", "outro", "break"):
                vel = 62
            d = ev.dur
            pattern = style
            if ev.section in ("intro", "outro"):
                pattern = "pad"
            if pattern in ("edm",) or energy > 0.8:
                # bass gõ eighth đều, nhấn phách
                steps = max(1, int(round(d / 0.5)))
                for k in range(steps):
                    p = r if k % 4 != 3 else (octave if k % 8 == 3 else r)
                    bass.append((ev.start + k * 0.5, 0.45,
                                 T.iclip(p, cls.BASS_LOW, cls.BASS_HIGH),
                                 int(vel * (1.0 if k % 2 == 0 else 0.82))))
            elif pattern in ("jazz", "classical") and nxt_root is not None:
                # walking: root - fifth - approach
                bass.append((ev.start, d * 0.45, r, vel))
                bass.append((ev.start + d * 0.5, d * 0.28, fifth, int(vel * 0.9)))
                approach = nxt_root - 1 if nxt_root > r else nxt_root + 1
                bass.append((ev.start + d * 0.75, d * 0.22,
                             T.iclip(approach, cls.BASS_LOW, cls.BASS_HIGH),
                             int(vel * 0.85)))
            elif pattern == "pad":
                bass.append((ev.start, d * 0.98, r, vel))
            else:
                # pop/ballad: root phách 1, fifth hoặc octave phách 3
                bass.append((ev.start, d * 0.55, r, vel))
                if d >= 2.0:
                    p = fifth if rng.random() < 0.5 else octave
                    bass.append((ev.start + d * 0.5, d * 0.45,
                                 T.iclip(p, cls.BASS_LOW, cls.BASS_HIGH),
                                 int(vel * 0.88)))
            prev_bass = r
        return T.sort_notes(bass)

    # ------------------------------------------------------------------
    @classmethod
    def harmonize_melody(cls, melody: Sequence[Note], plan: ChordPlan, spec,
                         max_dist=2, strong_only=True) -> Tuple[List[Note], Dict]:
        """
        Sửa nốt giai điệu nghịch cứng ở phách mạnh về nốt hợp âm gần nhất.
        Giữ nguyên nốt màu (tension) ở phách yếu để nhạc không bị "phẳng".
        """
        if not melody or not plan.events:
            return list(melody), {"fixed": 0, "consonance_before": 0.0,
                                  "consonance_after": 0.0}
        bpb = float(getattr(spec, "beats_per_bar", 4.0))
        root, scale = plan.root, plan.scale_type
        before = after = 0.0
        fixed = 0
        out: List[Note] = []
        for (s, d, p, v) in melody:
            ev = plan.chord_at(s)
            chord = ev.pitches if ev else []
            strong = T.is_strong_beat(s, bpb)
            c0 = T.consonance(p, chord, root, scale, strong)
            before += c0 * max(0.05, d)
            new_p = p
            need_fix = (c0 <= 0.15) or (strong and c0 < 0.45 and d >= 0.5)
            if need_fix and (strong or not strong_only):
                cand = T.nearest_consonant_pitch(p, chord, root, scale,
                                                 low=21, high=108, max_dist=max_dist)
                if cand != p and abs(cand - p) <= max_dist:
                    new_p = cand
                    fixed += 1
            after += T.consonance(new_p, chord, root, scale, strong) * max(0.05, d)
            out.append((s, d, int(new_p), v))
        tot = sum(max(0.05, d) for (_, d, _, _) in melody) or 1.0
        return out, {"fixed": fixed,
                     "consonance_before": round(before / tot, 3),
                     "consonance_after": round(after / tot, 3)}

    # ------------------------------------------------------------------
    @staticmethod
    def chord_melody_clashes(melody: Sequence[Note], plan: ChordPlan, spec) -> List[Dict]:
        """Danh sách điểm nghịch cứng để báo cáo/repair."""
        bpb = float(getattr(spec, "beats_per_bar", 4.0))
        out = []
        for (s, d, p, v) in melody:
            ev = plan.chord_at(s)
            if not ev:
                continue
            c = T.consonance(p, ev.pitches, plan.root, plan.scale_type,
                             T.is_strong_beat(s, bpb))
            if c <= 0.15:
                out.append({"beat": round(s, 3), "pitch": p, "consonance": c,
                            "chord": ev.quality, "degree": ev.degree})
        return out