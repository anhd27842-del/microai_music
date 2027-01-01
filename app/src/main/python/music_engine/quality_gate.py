"""
quality_gate.py - CỔNG CHẤT LƯỢNG ĐA CHIỀU (lớp chốt chặn nhạc dở).

MusicCritic bản cũ chỉ có 7 tiêu chí lỏng lẻo (bar_align chỉ tính phách 1,
in_scale tính cả bè đệm, không kiểm tra hoà âm/nhịp/cấu trúc/kết bài) và
batch_generator còn "vẫn giữ để chọn best" khi dưới ngưỡng ⇒ nhạc dở vẫn xuất.

QualityGate mới:
  * 12 chiều chấm điểm có trọng số (thang âm, hoà âm, nhịp, giai điệu,
    cấu trúc, độ dài, mật độ, dynamic, phối khí, mới lạ, kết bài, khoảng lặng).
  * CỔNG CỨNG: vi phạm là REJECT, không cho xuất file.
  * Phân loại PASS / REPAIRABLE / REJECT + gợi ý sửa cụ thể cho RepairEngine.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from . import theory as T
from .constants import INSTRUMENT_RANGE, SECTION_TEXTURE
from .rhythm_engine import RhythmEngine
from .theory import Note

WEIGHTS = {
    "scale": 10.0, "harmony": 14.0, "rhythm": 12.0, "melody": 14.0,
    "structure": 10.0, "duration": 8.0, "density": 6.0, "dynamics": 6.0,
    "arrangement": 8.0, "novelty": 4.0, "ending": 4.0, "silence": 4.0,
}

PASS, REPAIRABLE, REJECT = "PASS", "REPAIRABLE", "REJECT"


@dataclass
class QualityReport:
    total: float = 0.0
    verdict: str = REJECT
    scores: Dict[str, float] = field(default_factory=dict)
    metrics: Dict[str, float] = field(default_factory=dict)
    issues: List[Dict] = field(default_factory=list)
    hints: List[str] = field(default_factory=list)
    hard_fail: List[str] = field(default_factory=list)

    def as_dict(self) -> Dict:
        return {"total": round(self.total, 2), "verdict": self.verdict,
                "scores": self.scores, "metrics": self.metrics,
                "issues": self.issues, "hints": self.hints,
                "hard_fail": self.hard_fail}

    def summary(self) -> str:
        top = ", ".join(f"{k}={v:.2f}" for k, v in sorted(self.scores.items()))
        return (f"{self.verdict} {self.total:.1f}/100 | {top}"
                + (f" | hard_fail={self.hard_fail}" if self.hard_fail else ""))


class QualityGate:
    # ngưỡng mặc định (có thể override qua spec)
    DEFAULTS = {
        "min_notes": 24,
        "min_duration_sec": 8.0,
        "min_scale": 0.80,
        "min_strong_consonance": 0.62,
        "min_grid": 0.70,
        "max_gap_beats": 6.0,
        "min_range": 5,
        "max_range": 34,
        "max_monotone": 8,
        "max_repetition": 0.72,
        "max_overlap": 0.30,
        "min_coverage": 0.82,
        "min_score": 68.0,
        "repair_score": 52.0,
    }

    # ------------------------------------------------------------------
    @classmethod
    def thresholds(cls, spec) -> Dict[str, float]:
        th = dict(cls.DEFAULTS)
        for k in th:
            v = getattr(spec, k, None)
            if v is not None:
                th[k] = v
        strict = getattr(spec, "strict_quality", True)
        if not strict:
            th["min_score"] = max(40.0, th["min_score"] - 12)
            th["min_scale"] -= 0.10
            th["min_strong_consonance"] -= 0.10
            th["min_grid"] -= 0.15
        return th

    # ------------------------------------------------------------------
    @classmethod
    def evaluate(cls, melody: Sequence[Note], spec, harmony=None, structure=None,
                 tracks=None, novelty_tracker=None,
                 target_beats: Optional[float] = None) -> QualityReport:
        th = cls.thresholds(spec)
        rep = QualityReport()
        melody = T.sort_notes(melody)
        bpb = float(getattr(spec, "beats_per_bar", 4.0))
        bpm = float(getattr(spec, "bpm", 120))
        root = harmony.root if harmony else int(getattr(spec, "root_pitch", 60))
        scale = harmony.scale_type if harmony else getattr(spec, "scale_type", "major")
        grid = RhythmEngine.adaptive_grid(spec)
        all_notes = T.sort_notes([n for t in (tracks or []) for n in t.notes]) if tracks else melody
        total_beats = T.notes_end(all_notes) if all_notes else 0.0
        dur_sec = total_beats * 60.0 / max(bpm, 1e-6)
        if target_beats is None:
            target_beats = (structure.total_beats if structure
                            else float(getattr(spec, "duration_sec", 30.0)) * bpm / 60.0)

        n = len(melody)
        if n == 0:
            rep.hard_fail.append("no_melody")
            rep.verdict = REJECT
            rep.hints.append("generate_again")
            return rep

        # ---------------- 1. Thang âm ----------------
        scale_align = T.key_alignment(melody, root, scale)
        s_scale = T.clip((scale_align - 0.55) / 0.42, 0.0, 1.0)

        # ---------------- 2. Hoà âm ----------------
        cons_all = cons_strong = 0.0
        w_all = w_strong = 0.0
        clashes = 0
        if harmony and harmony.events:
            for (s, d, p, v) in melody:
                ev = harmony.chord_at(s)
                chord = ev.pitches if ev else []
                strong = T.is_strong_beat(s, bpb)
                c = T.consonance(p, chord, root, scale, strong)
                w = max(0.05, d)
                cons_all += c * w
                w_all += w
                if strong:
                    cons_strong += c * w
                    w_strong += w
                    if c <= 0.15:
                        clashes += 1
            cons_all /= max(w_all, 1e-6)
            cons_strong /= max(w_strong, 1e-6)
        else:
            cons_all = cons_strong = scale_align
        s_harmony = T.clip((cons_strong - 0.35) / 0.6, 0.0, 1.0) * 0.7 \
            + T.clip((cons_all - 0.3) / 0.65, 0.0, 1.0) * 0.3

        # ---------------- 3. Nhịp ----------------
        rm = RhythmEngine.metrics(melody, grid, bpb)
        grid_ratio = rm["grid_ratio"]
        s_rhythm = (T.clip((grid_ratio - 0.4) / 0.58, 0.0, 1.0) * 0.55
                    + T.clip(1.0 - rm["overlap_ratio"] * 2.2, 0.0, 1.0) * 0.25
                    + T.clip(rm["ioi_entropy"] / 0.85, 0.0, 1.0) * 0.20)

        # ---------------- 4. Giai điệu ----------------
        leap = T.leap_ratio(melody, 7)
        step = T.step_ratio(melody)
        rng = T.pitch_range(melody)
        mono = T.longest_monotone_run(melody)
        rept = T.repetition_ratio(melody, 4)
        s_leap = T.clip(1.0 - abs(leap - 0.14) * 3.2, 0.0, 1.0)
        s_step = T.clip((step - 0.25) / 0.45, 0.0, 1.0)
        s_range = T.clip((rng - 4) / 9.0, 0.0, 1.0) * (1.0 if rng <= 30 else 0.6)
        s_mono = T.clip(1.0 - max(0, mono - 3) / 6.0, 0.0, 1.0)
        s_rep = T.clip(1.0 - max(0.0, rept - 0.25) / 0.55, 0.0, 1.0)
        s_melody = (s_leap * 0.24 + s_step * 0.22 + s_range * 0.2
                    + s_mono * 0.16 + s_rep * 0.18)

        # ---------------- 5. Cấu trúc ----------------
        coverage = T.clip(total_beats / max(target_beats, 1e-6), 0.0, 1.3)
        s_struct = T.clip((coverage - 0.5) / 0.45, 0.0, 1.0)
        section_hits = 0
        motif_recur = 0.0
        if structure and structure.spans:
            covered = set()
            for sp in structure.spans:
                if any(sp.contains(s) for (s, _, _, _) in melody):
                    covered.add(sp.index)
            section_hits = len(covered) / len(structure.spans)
            s_struct = s_struct * 0.55 + section_hits * 0.45
            # motif tái hiện: so contour các đoạn cùng motif
            groups: Dict[str, List[List[int]]] = {}
            for sp in structure.spans:
                seg = [x for x in melody if sp.contains(x[0])]
                if len(seg) >= 4:
                    groups.setdefault(sp.motif, []).append(T.contour(seg, 12))
            sims = []
            for _, cs in groups.items():
                for i in range(1, len(cs)):
                    sims.append(T.contour_similarity(cs[0], cs[i]))
            motif_recur = T.mean(sims) if sims else 0.0
            if sims:
                # tái hiện vừa phải (0.35-0.8) là tốt: có nhận diện nhưng không lặp chết
                s_struct = s_struct * 0.8 + T.clip(
                    1.0 - abs(motif_recur - 0.58) * 1.6, 0.0, 1.0) * 0.2

        # ---------------- 6. Độ dài ----------------
        target_sec = float(getattr(spec, "duration_sec", 30.0))
        s_duration = T.clip(1.0 - abs(dur_sec - target_sec) / max(target_sec, 1.0), 0.0, 1.0)

        # ---------------- 7. Mật độ ----------------
        density = n / max(total_beats, 1e-6)
        ideal = 1.1 + 1.5 * float(getattr(spec, "energy", 0.5))
        s_density = T.clip(1.0 - abs(density - ideal) / max(ideal, 0.6), 0.0, 1.0)

        # ---------------- 8. Dynamics ----------------
        vels = [v for (_, _, _, v) in melody]
        spread = T.stdev(vels)
        s_dyn = T.clip((spread - 2.0) / 14.0, 0.0, 1.0)
        arc_corr = 0.0
        if structure and len(melody) >= 8:
            xs = [structure.dynamic_at(s) for (s, _, _, _) in melody]
            arc_corr = T._corr(xs, vels)
            s_dyn = s_dyn * 0.6 + T.clip((arc_corr + 0.2) / 1.0, 0.0, 1.0) * 0.4

        # ---------------- 9. Phối khí ----------------
        roles = len(tracks) if tracks else 1
        has_drums = any(t.is_drum for t in (tracks or []))
        want_drums = float(getattr(spec, "energy", 0.5)) > 0.42 and getattr(spec, "use_drums", True)
        s_arr = T.clip((roles - 1) / 4.0, 0.0, 1.0)
        if want_drums:
            s_arr = s_arr * 0.75 + (0.25 if has_drums else 0.0)
        # tách biệt âm vực giữa melody và bass
        if tracks:
            bass_notes = [x for t in tracks if t.name == "Bass" for x in t.notes]
            if bass_notes and melody:
                sep = T.mean([p for (_, _, p, _) in melody]) - T.mean([p for (_, _, p, _) in bass_notes])
                s_arr = s_arr * 0.85 + T.clip((sep - 6) / 18.0, 0.0, 1.0) * 0.15

        # ---------------- 10. Mới lạ ----------------
        novelty = 1.0
        if novelty_tracker is not None:
            try:
                _, sim = novelty_tracker.is_too_similar(melody, threshold=0.85)
                novelty = 1.0 - sim
            except Exception:
                novelty = 1.0
        s_novelty = T.clip(novelty / 0.6, 0.0, 1.0)

        # ---------------- 11. Kết bài ----------------
        last_s, last_d, last_p, _ = melody[-1]
        end_ratio = (last_s + last_d) / max(target_beats, 1e-6)
        tonic_ok = (last_p - root) % 12 == 0
        fifth_ok = (last_p - root) % 12 == 7
        s_end = T.clip((end_ratio - 0.7) / 0.3, 0.0, 1.0) * 0.6 \
            + (0.4 if tonic_ok else (0.22 if fifth_ok else 0.0))
        if last_d >= 1.0:
            s_end = min(1.0, s_end + 0.1)

        # ---------------- 12. Khoảng lặng ----------------
        max_gap = rm["max_gap"]
        lead_silence = melody[0][0]
        s_sil = T.clip(1.0 - max(0.0, max_gap - bpb) / (bpb * 2), 0.0, 1.0) * 0.7 \
            + T.clip(1.0 - lead_silence / max(bpb, 1.0), 0.0, 1.0) * 0.3

        scores = {
            "scale": s_scale, "harmony": s_harmony, "rhythm": s_rhythm,
            "melody": s_melody, "structure": s_struct, "duration": s_duration,
            "density": s_density, "dynamics": s_dyn, "arrangement": s_arr,
            "novelty": s_novelty, "ending": s_end, "silence": s_sil,
        }
        rep.scores = {k: round(T.clip(v, 0.0, 1.0), 3) for k, v in scores.items()}
        rep.total = round(sum(WEIGHTS[k] * T.clip(v, 0, 1) for k, v in scores.items()), 2)
        rep.metrics = {
            "n_notes": n, "n_all_notes": len(all_notes), "duration_sec": round(dur_sec, 2),
            "total_beats": round(total_beats, 2), "target_beats": round(target_beats, 2),
            "scale_align": round(scale_align, 3), "consonance": round(cons_all, 3),
            "strong_consonance": round(cons_strong, 3), "clashes": clashes,
            "grid_ratio": grid_ratio, "overlap_ratio": rm["overlap_ratio"],
            "ioi_entropy": rm["ioi_entropy"], "syncopation": rm["syncopation"],
            "leap_ratio": round(leap, 3), "step_ratio": round(step, 3),
            "pitch_range": rng, "monotone_run": mono, "repetition": round(rept, 3),
            "density": round(density, 3), "velocity_spread": round(spread, 2),
            "arc_corr": round(arc_corr, 3), "roles": roles,
            "section_coverage": round(section_hits, 3), "motif_recurrence": round(motif_recur, 3),
            "max_gap": max_gap, "lead_silence": round(lead_silence, 3),
            "coverage": round(coverage, 3), "novelty": round(novelty, 3),
            "jump_ratio": round(T.leap_ratio(melody, 12), 3),
            "bar_align": round(T.on_grid_ratio(melody, grid=0.25, tol=0.05), 3),
            "in_scale": round(scale_align, 3),
        }

        # ---------------- CỔNG CỨNG ----------------
        hf: List[str] = []
        hints: List[str] = []
        issues: List[Dict] = []

        def issue(code, severity, detail, hint=None):
            issues.append({"code": code, "severity": severity, "detail": detail})
            if hint and hint not in hints:
                hints.append(hint)

        if n < th["min_notes"]:
            hf.append("too_few_notes")
            issue("too_few_notes", "hard", f"{n} nốt < {th['min_notes']}", "regenerate_longer")
        if dur_sec < th["min_duration_sec"]:
            hf.append("too_short")
            issue("too_short", "hard", f"{dur_sec:.1f}s < {th['min_duration_sec']}s",
                  "regenerate_longer")
        if scale_align < th["min_scale"]:
            hf.append("out_of_key")
            issue("out_of_key", "hard", f"khớp thang âm {scale_align*100:.0f}%", "snap_scale")
        if cons_strong < th["min_strong_consonance"]:
            hf.append("dissonant")
            issue("dissonant", "hard", f"thuận tai phách mạnh {cons_strong*100:.0f}%",
                  "harmonize")
        if grid_ratio < th["min_grid"]:
            hf.append("off_grid")
            issue("off_grid", "hard", f"đúng lưới {grid_ratio*100:.0f}%", "quantize")
        if max_gap > th["max_gap_beats"]:
            hf.append("big_silence")
            issue("big_silence", "hard", f"khoảng lặng {max_gap:.1f} beat", "fill_gaps")
        if rng < th["min_range"]:
            hf.append("flat_melody")
            issue("flat_melody", "hard", f"âm vực chỉ {rng} nửa cung", "vary_pitch")
        if rng > th["max_range"]:
            issue("too_wide", "soft", f"âm vực {rng} nửa cung", "compress_range")
        if mono > th["max_monotone"]:
            hf.append("monotone")
            issue("monotone", "hard", f"{mono} nốt lặp cao độ liên tiếp", "break_monotony")
        if rept > th["max_repetition"]:
            hf.append("looping")
            issue("looping", "hard", f"lặp chuỗi quãng {rept*100:.0f}%", "develop_motif")
        if rm["overlap_ratio"] > th["max_overlap"]:
            hf.append("overlapping")
            issue("overlapping", "hard", f"chồng nốt {rm['overlap_ratio']*100:.0f}%",
                  "resolve_overlaps")
        if coverage < th["min_coverage"]:
            hf.append("short_structure")
            issue("short_structure", "hard", f"phủ cấu trúc {coverage*100:.0f}%",
                  "extend_sections")
        if leap > 0.42:
            issue("too_jumpy", "soft", f"nhảy quãng {leap*100:.0f}%", "balance_motion")
        if step < 0.22:
            issue("no_stepwise", "soft", f"bước tiến chỉ {step*100:.0f}%", "balance_motion")
        if spread < 2.5:
            issue("flat_dynamics", "soft", "vận tốc phẳng", "apply_dynamics")
        if end_ratio < 0.85:
            issue("abrupt_end", "soft", "kết thúc cụt", "fix_ending")
        if not tonic_ok and not fifth_ok:
            issue("weak_cadence", "soft", "kết không về chủ âm", "fix_cadence")
        if want_drums and not has_drums:
            issue("no_drums", "soft", "thiếu trống", "add_drums")
        if roles < 3:
            issue("thin_arrangement", "soft", f"chỉ {roles} bè", "arrange")
        if novelty < 0.25:
            issue("stale", "soft", "trùng lặp lịch sử", "transform_motif")

        rep.issues = issues
        rep.hard_fail = hf
        if hf:
            rep.verdict = REPAIRABLE if rep.total >= th["repair_score"] else REJECT
            if "generate_again" not in hints and rep.total < th["repair_score"]:
                hints.append("generate_again")
        elif rep.total >= th["min_score"]:
            rep.verdict = PASS
        else:
            rep.verdict = REPAIRABLE
            hints.append("polish")
        rep.hints = hints
        return rep