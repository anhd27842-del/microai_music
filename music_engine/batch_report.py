"""BatchReport - xuất báo cáo JSON/CSV."""
import csv
import json
from pathlib import Path


class BatchReport:
    @staticmethod
    def write_json(candidates, out_path: Path):
        try:
            data = []
            for c in candidates:
                data.append({
                    "path": c["path"],
                    "seed": c["seed"],
                    "score": c["score"],
                })
            out_path.write_text(
                json.dumps(data, ensure_ascii=False, indent=2),
                encoding="utf-8")
        except Exception as e:
            print(f"  ⚠️ BatchReport JSON lỗi: {e}")

    @staticmethod
    def write_csv(candidates, out_path: Path):
        try:
            with open(out_path, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow([
                    "path", "seed", "total", "duration_sec", "in_scale",
                    "jump_ratio", "bar_align", "density", "novelty",
                    "n_notes", "notes_score",
                ])
                for c in candidates:
                    s = c["score"]
                    m = s.get("metrics", {})
                    sc = s.get("scores", {})
                    w.writerow([
                        c["path"], c["seed"], s.get("total", 0),
                        m.get("duration_sec", 0), m.get("in_scale", 0),
                        m.get("jump_ratio", 0), m.get("bar_align", 0),
                        m.get("density", 0), m.get("novelty", sc.get("novelty", 0)),
                        m.get("n_notes", 0), sc.get("density", 0),
                    ])
        except Exception as e:
            print(f"  ⚠️ BatchReport CSV lỗi: {e}")