"""BatchGenerator - sinh nhiều candidate qua MusicPipeline 18.0 (FIXED 18.1)."""
from __future__ import annotations

import random
import shutil
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from .pipeline import MusicPipeline, PipelineResult
from . import ui
from .ui import C, c


def _make_batch_dir(out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    batch_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    batch_dir = out_dir / batch_id
    counter = 1
    while batch_dir.exists():
        batch_dir = out_dir / f"{batch_id}_{counter:02d}"
        counter += 1
    batch_dir.mkdir(parents=True)
    return batch_dir


def _prepare_batch_structure(batch_dir: Path):
    (batch_dir / "mid").mkdir(exist_ok=True)
    (batch_dir / "mp3").mkdir(exist_ok=True)
    (batch_dir / "reports").mkdir(exist_ok=True)


def batch_generate_and_pick(args, model=None, tok=None, decoder=None,
                            spec=None, bos_id=None, eos_id=None, device=None,
                            out_dir: Path = None, n_candidates: int = 5,
                            novelty_tracker=None, plan=None,
                            min_duration: float = 5.0, soundfont: str = None,
                            min_bar_align: float = 0.05, max_jump: float = 0.5,
                            keep_all: bool = False, fallback: bool = False):
    """Sinh n_candidates qua MusicPipeline, chấm điểm, chọn best."""
    out_dir = Path(out_dir)
    batch_dir = _make_batch_dir(out_dir)
    _prepare_batch_structure(batch_dir)

    batch_id = batch_dir.name
    ui.header(f"BATCH GENERATION · {n_candidates} CANDIDATES", "🎲", C.BRIGHT_CYAN)
    ui.info(f"Thư mục: {batch_dir}")

    candidates: List[Dict[str, Any]] = []
    original_duration = spec.duration_sec if spec else 30.0
    base_seed = getattr(spec, "seed", None) if spec else None
    if base_seed is None:
        base_seed = 42

    for i in range(n_candidates):
        seed_val = int(base_seed) + i * 1000
        midi_path = batch_dir / "mid" / f"cand_{i:02d}_seed{seed_val}.mid"

        print()
        ui.subheader(f"🎲 Candidate {i+1}/{n_candidates}  ·  seed={seed_val}")

        if spec:
            spec.seed = seed_val
            spec.duration_sec = original_duration

        try:
            result: PipelineResult = MusicPipeline.run(
                spec, str(midi_path),
                fallback=fallback,
                model=model, tok=tok, decoder=decoder,
                bos_id=bos_id, eos_id=eos_id, device=device,
                novelty_tracker=novelty_tracker,
                soundfont=soundfont,
                mp3=getattr(args, "mp3", True),
                max_repair_rounds=4,
                verbose=True,
            )

            if not result.success:
                ui.error(f"Candidate {i+1} thất bại: {result.error}")
                continue

            score_dict = result.report.as_dict()
            total = score_dict.get("total", 0.0)
            metrics = score_dict.get("metrics", {})
            scores = score_dict.get("scores", {})

            ba = scores.get("structure", 0)
            jr = 1.0 - scores.get("melody", 1)
            passes_filter = (ba >= min_bar_align) and (jr <= max_jump)

            verdict = result.report.verdict
            if verdict == "PASS":
                verdict_color = C.BRIGHT_GREEN
            elif verdict == "REPAIRABLE":
                verdict_color = C.BRIGHT_YELLOW
            else:
                verdict_color = C.BRIGHT_RED

            print(c(f"  📊 Score: ", C.CYAN) +
                  c(f"{total:.1f}/100", C.BRIGHT_GREEN, C.BOLD) +
                  c(f" | dur={metrics.get('duration_sec', 0):.1f}s", C.WHITE) +
                  c(f" | notes={metrics.get('n_notes', 0)}", C.WHITE) +
                  c(f" | ", C.WHITE) +
                  c(f"{verdict}", verdict_color, C.BOLD))

            candidates.append({
                "idx": i,
                "path": str(midi_path),
                "mp3_path": result.mp3_path,
                "score": score_dict,
                "seed": seed_val,
                "notes": result.notes,
                "passes_filter": passes_filter,
                "verdict": result.report.verdict,
                "issues": result.report.issues,
                "hints": result.report.hints,
                "fallback_used": result.fallback_used,
            })

        except Exception as e:
            ui.error(f"Lỗi candidate {i+1}: {e}")
            traceback.print_exc()
            continue

    if not candidates:
        ui.error("Không sinh được candidate nào")
        return None

    # ---- Chọn best ----
    filtered = [x for x in candidates if x["passes_filter"]]
    pick_pool = filtered if filtered else candidates
    best = max(pick_pool, key=lambda x: x["score"].get("total", 0))
    if not filtered:
        ui.warning("Không có candidate nào đạt ngưỡng → lấy best theo điểm số")

    # ---- Đổi tên ----
    for idx, cand in enumerate(candidates):
        src = Path(cand["path"])
        if src.exists():
            new_name = f"candidate_{idx:02d}_score{cand['score'].get('total', 0):.1f}.mid"
            dst = batch_dir / "mid" / new_name
            try:
                if src != dst:
                    shutil.move(str(src), str(dst))
                cand["path"] = str(dst)
            except Exception as e:
                ui.warning(f"Không đổi tên được {src.name}: {e}")

    # ---- Copy best ----
    best_src = Path(best["path"])
    best_mid = batch_dir / "mid" / "best.mid"
    if best_src.exists():
        shutil.copy(best_src, best_mid)

    best_mp3 = batch_dir / "mp3" / "best.mp3"
    mp3_ok = False
    if getattr(args, "mp3", True) and best and best.get("mp3_path"):
        try:
            shutil.copy(best["mp3_path"], str(best_mp3))
            mp3_ok = True
        except Exception:
            mp3_ok = False

    # ---- Báo cáo ----
    from .report import QualityReportWriter
    QualityReportWriter.write_json(candidates, batch_dir / "reports" / "batch.json")
    QualityReportWriter.write_csv(candidates, batch_dir / "reports" / "batch.csv")
    QualityReportWriter.write_summary(candidates, batch_dir / "reports" / "summary.md")

    # ---- Bảng tổng kết ----
    print()
    rows = []
    for idx, cand in enumerate(candidates):
        s = cand["score"]
        m = s.get("metrics", {})
        is_best = cand is best
        marker = "🏆" if is_best else "  "
        rows.append([
            f"{marker} #{idx:02d}",
            f"{s.get('total', 0):.1f}",
            f"{m.get('duration_sec', 0):.1f}s",
            f"{m.get('n_notes', 0)}",
            cand["verdict"],
        ])
    ui.table(
        ["#", "Score", "Dur", "Notes", "Verdict"],
        rows,
        col_widths=[8, 8, 8, 8, 12],
        color=C.BRIGHT_CYAN,
    )

    best_total = best["score"].get("total", 0.0)
    print()
    ui.box("🏆 BẢN TỐT NHẤT", [
        f"{c('Score', C.CYAN)}: {c(f'{best_total:.1f}/100', C.BRIGHT_GREEN, C.BOLD)}",
        f"{c('MIDI', C.CYAN)}: {best_mid}",
        f"{c('MP3', C.CYAN)}: {best_mp3 if mp3_ok else '(không có)'}",
    ], color=C.BRIGHT_GREEN)

    return {
        "batch_dir": str(batch_dir),
        "batch_id": batch_id,
        "best_midi": str(best_mid),
        "best_mp3": str(best_mp3) if mp3_ok else None,
        "best_score": best["score"],
        "all_candidates": candidates,
    }