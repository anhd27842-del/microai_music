"""
structure_engine.py - LỚP CHỐNG NHẠC VÔ CẤU TRÚC / CỤT NGỦN.

Bản cũ chia section theo token và để Composer tự do chạy, kết quả:
section dài ngắn loạn, không có cao trào, kết thúc đột ngột.

Lớp mới quy hoạch cấu trúc THEO Ô NHỊP (bar) trước khi sinh:
  * Mỗi section tối thiểu 2 bar, ranh giới làm tròn theo bar.
  * Đường cong năng lượng (dynamic arc) + build-up + drop + outro decay.
  * Bản đồ motif A/B/C: section lặp lại phải tái hiện motif có biến tấu
    (nguyên tắc AABA) thay vì sinh mới hoàn toàn hoặc lặp y nguyên.
  * Điểm chuyển đoạn (fill/riser/crash) và cadence kết bài.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from .constants import DYNAMIC_ARC

MOTIF_BY_SECTION = {
    "intro": "A", "verse": "A", "theme": "A",
    "chorus": "B", "drop": "B", "variation": "A'",
    "bridge": "C", "break": "C", "build": "R",
    "coda": "A", "outro": "A",
}


@dataclass
class SectionSpan:
    name: str
    index: int
    occurrence: int
    start_beat: float
    end_beat: float
    bars: int
    energy: float
    dynamic: float
    motif: str = "A"
    variation: int = 0
    beats_per_bar: float = 4.0

    @property
    def length_beats(self) -> float:
        return self.end_beat - self.start_beat

    @property
    def start_bar(self) -> int:
        return int(round(self.start_beat / max(1.0, self.beats_per_bar)))

    def contains(self, beat: float) -> bool:
        return self.start_beat - 1e-6 <= beat < self.end_beat - 1e-6


@dataclass
class StructurePlan:
    spans: List[SectionSpan] = field(default_factory=list)
    beats_per_bar: float = 4.0
    total_beats: float = 0.0
    climax_beat: float = 0.0
    notes_log: List[str] = field(default_factory=list)

    def section_at(self, beat: float) -> Optional[SectionSpan]:
        for s in self.spans:
            if s.contains(beat):
                return s
        return self.spans[-1] if self.spans else None

    def dynamic_at(self, beat: float) -> float:
        s = self.section_at(beat)
        if not s:
            return 0.6
        # nội suy nhẹ trong section để có hơi thở (crescendo cuối build)
        frac = (beat - s.start_beat) / max(1e-6, s.length_beats)
        if s.name == "build":
            return min(1.0, s.dynamic + 0.25 * frac)
        if s.name == "outro":
            return max(0.18, s.dynamic * (1.0 - 0.5 * frac))
        return s.dynamic

    @property
    def markers(self) -> List[Tuple[float, str]]:
        return [(s.start_beat, f"{s.name}#{s.occurrence}") for s in self.spans]

    @property
    def total_bars(self) -> int:
        return int(round(self.total_beats / self.beats_per_bar))


class StructureEngine:
    MIN_BARS = 2

    @classmethod
    def plan_sections(cls, spec, total_beats: Optional[float] = None) -> List[SectionSpan]:
        return cls.build(spec, total_beats).spans

    @classmethod
    def build(cls, spec, total_beats: Optional[float] = None) -> StructurePlan:
        bpb = float(getattr(spec, "beats_per_bar", 4.0))
        bpm = float(getattr(spec, "bpm", 120))
        dur = float(getattr(spec, "duration_sec", 30.0))
        if total_beats is None:
            total_beats = max(bpb * 4, dur * bpm / 60.0)
        total_bars = max(4, int(round(total_beats / bpb)))

        sections = list(getattr(spec, "sections", []) or [])
        if not sections:
            sections = [("intro", 0.12), ("verse", 0.33), ("chorus", 0.30),
                        ("bridge", 0.10), ("outro", 0.15)]
        # chuẩn hoá tỉ lệ
        ssum = sum(max(0.01, r) for _, r in sections)
        ratios = [(n, max(0.01, r) / ssum) for n, r in sections]

        # phân bổ bar tối thiểu 2, sau đó bù/trừ vào section dài nhất
        bars = [max(cls.MIN_BARS, int(round(total_bars * r))) for _, r in ratios]
        diff = total_bars - sum(bars)
        order = sorted(range(len(bars)), key=lambda i: -ratios[i][1])
        k = 0
        while diff != 0 and order:
            i = order[k % len(order)]
            if diff > 0:
                bars[i] += 1
                diff -= 1
            elif bars[i] > cls.MIN_BARS:
                bars[i] -= 1
                diff += 1
            k += 1
            if k > 1000:
                break

        energy = float(getattr(spec, "energy", 0.5))
        plan = StructurePlan(beats_per_bar=bpb)
        cursor = 0.0
        counters: Dict[str, int] = {}
        motif_seen: Dict[str, int] = {}
        climax_name = getattr(spec, "climax_section", "") or "chorus"
        for i, ((name, _ratio), nb) in enumerate(zip(ratios, bars)):
            occ = counters.get(name, 0)
            counters[name] = occ + 1
            base_dyn = DYNAMIC_ARC.get(name, 0.6)
            dyn = min(1.0, max(0.15, base_dyn * (0.75 + 0.45 * energy)))
            motif = MOTIF_BY_SECTION.get(name, "A")
            var = motif_seen.get(motif, 0)
            motif_seen[motif] = var + 1
            span = SectionSpan(name=name, index=i, occurrence=occ,
                               start_beat=cursor, end_beat=cursor + nb * bpb,
                               bars=nb, energy=energy, dynamic=dyn,
                               motif=motif, variation=var, beats_per_bar=bpb)
            plan.spans.append(span)
            cursor += nb * bpb
        plan.total_beats = cursor
        climax = [s for s in plan.spans if s.name == climax_name]
        if not climax:
            climax = [max(plan.spans, key=lambda s: s.dynamic)]
        plan.climax_beat = climax[0].start_beat
        plan.notes_log.append(
            f"Cấu trúc {len(plan.spans)} section / {plan.total_bars} bar "
            f"({cursor * 60.0 / bpm:.1f}s), cao trào tại bar "
            f"{int(plan.climax_beat / bpb) + 1}")
        return plan

    # ------------------------------------------------------------------
    @staticmethod
    def transition_events(plan: StructurePlan, spec) -> List[Dict]:
        """Điểm cần fill/riser/crash để chuyển đoạn không bị 'khâu'."""
        out = []
        bpb = plan.beats_per_bar
        for i, s in enumerate(plan.spans):
            nxt = plan.spans[i + 1] if i + 1 < len(plan.spans) else None
            if nxt is None:
                out.append({"beat": s.end_beat - bpb * 0.5, "kind": "final_cadence",
                            "section": s.name})
                continue
            if nxt.dynamic > s.dynamic + 0.12:
                out.append({"beat": s.end_beat - bpb * 0.5, "kind": "riser",
                            "section": s.name})
                out.append({"beat": nxt.start_beat, "kind": "crash",
                            "section": nxt.name})
            elif nxt.dynamic < s.dynamic - 0.15:
                out.append({"beat": s.end_beat - bpb * 0.25, "kind": "fill",
                            "section": s.name})
            elif s.name != nxt.name:
                out.append({"beat": s.end_beat - bpb * 0.25, "kind": "fill",
                            "section": s.name})
        return out

    @staticmethod
    def describe(plan: StructurePlan) -> str:
        rows = [f"  {s.name:>9s}#{s.occurrence}  bar "
                f"{int(s.start_beat / plan.beats_per_bar) + 1:>3d}-"
                f"{int(s.end_beat / plan.beats_per_bar):>3d}  "
                f"dyn={s.dynamic:.2f}  motif={s.motif}{'+' + str(s.variation) if s.variation else ''}"
                for s in plan.spans]
        return "\n".join(rows)