"""
report.py - Ghi báo cáo chất lượng bản dựng (JSON/CSV) cho pipeline 18.0.

QualityReportWriter nhận danh sách kết quả candidate và xuất:
  * batch.json - chi tiết từng candidate (điểm, metrics, vấn đề, gợi ý)
  * batch.csv  - bảng tóm tắt để so sánh nhanh
  * summary.md - báo cáo văn bản dễ đọc trên Termux
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Dict, List


class QualityReportWriter:
    @staticmethod
    def write_json(candidates: List[Dict[str, Any]], path: Path) -> None:
        """Ghi chi tiết từng candidate ra JSON."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "n_candidates": len(candidates),
            "candidates": [
                {
                    "idx": c.get("idx", i),
                    "seed": c.get("seed"),
                    "path": c.get("path"),
                    "score": c.get("score", {}),
                    "passes_filter": c.get("passes_filter", False),
                    "verdict": c.get("verdict", "UNKNOWN"),
                    "issues": c.get("issues", []),
                    "hints": c.get("hints", []),
                }
                for i, c in enumerate(candidates)
            ],
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                        encoding="utf-8")

    @staticmethod
    def write_csv(candidates: List[Dict[str, Any]], path: Path) -> None:
        """Ghi bảng tóm tắt ra CSV."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        fields = ["idx", "seed", "total", "verdict", "passes_filter",
                  "scale", "harmony", "rhythm", "melody", "structure",
                  "duration", "density", "dynamics", "arrangement",
                  "novelty", "ending", "silence", "duration_sec", "n_notes"]
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            for i, c in enumerate(candidates):
                score = c.get("score", {}) or {}
                scores = score.get("scores", {}) or {}
                metrics = score.get("metrics", {}) or {}
                row = {
                    "idx": c.get("idx", i),
                    "seed": c.get("seed", ""),
                    "total": score.get("total", 0),
                    "verdict": score.get("verdict", ""),
                    "passes_filter": c.get("passes_filter", False),
                }
                for k in fields[5:]:
                    if k in scores:
                        row[k] = scores[k]
                    elif k in metrics:
                        row[k] = metrics[k]
                    else:
                        row[k] = ""
                writer.writerow(row)

    @staticmethod
    def write_summary(candidates: List[Dict[str, Any]], path: Path) -> None:
        """Ghi báo cáo văn bản tóm tắt (dễ đọc trên terminal/Termux)."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        lines = []
        lines.append("=" * 60)
        lines.append("📊 BÁO CÁO CHẤT LƯỢNG BẢN XÂU DỰNG")
        lines.append("=" * 60)
        lines.append(f"Tổng số candidate: {len(candidates)}")
        lines.append("")
        # sắp xếp theo điểm giảm dần
        sorted_cands = sorted(candidates,
                              key=lambda c: (c.get("score", {}) or {}).get("total", 0),
                              reverse=True)
        for i, c in enumerate(sorted_cands):
            score = c.get("score", {}) or {}
            verdict = score.get("verdict", "UNKNOWN")
            total = score.get("total", 0)
            seed = c.get("seed", "?")
            passes = "✅" if c.get("passes_filter") else "⚠️"
            lines.append(f"  [{i+1:2d}] seed={seed}  score={total:6.1f}/100  "
                         f"verdict={verdict:10s} {passes}")
            scores = score.get("scores", {}) or {}
            if scores:
                top = ", ".join(f"{k}={v:.2f}" for k, v in sorted(scores.items()))
                lines.append(f"         {top}")
            issues = score.get("issues", []) or []
            if issues:
                issue_str = "; ".join(f"{it.get('code','?')}({it.get('severity','?')})"
                                      for it in issues[:4])
                lines.append(f"         ⚠️ {issue_str}")
        lines.append("")
        lines.append("=" * 60)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
