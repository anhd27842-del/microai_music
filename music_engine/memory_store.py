"""memory_store.py - Lưu trữ cục bộ siêu nhẹ cho điện thoại (v20.0).

Bao gồm:
  * #3  MotifMemoryStore: lưu motif SQLite/JSON, phát hiện trùng >85% và biến tấu tự động
  * #12 SessionStore: lưu/mở/tiếp tục phiên sáng tác (idea, spec, seed, prompt, kết quả)
  * #13 DeltaSyncManifest: lập danh sách file mới/thay đổi để đồng bộ Drive local-first
  * #18 DashboardStore: thống kê SQLite (số bài, thời gian TB, điểm TB, top 3)
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import asdict, is_dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from .theory_graph import MotifVariations, NoteTuple


def _compute_contour(notes: Sequence[NoteTuple], window: int = 16) -> List[int]:
    ordered = sorted(notes, key=lambda n: n[0])
    out: List[int] = []
    for i in range(1, min(window, len(ordered))):
        diff = ordered[i][2] - ordered[i - 1][2]
        out.append(1 if diff > 0 else (-1 if diff < 0 else 0))
    return out


def _contour_similarity(a: Sequence[int], b: Sequence[int]) -> float:
    m = min(len(a), len(b))
    if m == 0:
        return 0.0
    return sum(1 for i in range(m) if a[i] == b[i]) / m


def _fingerprint(notes: Sequence[NoteTuple]) -> str:
    ordered = sorted(notes, key=lambda n: n[0])[:8]
    raw = "|".join(
        f"{p if i == 0 else p - ordered[i - 1][2]:+d}:{round(d, 2)}"
        for i, (_s, d, p, _v) in enumerate(ordered)
    )
    return hashlib.md5(raw.encode("utf-8")).hexdigest()[:12]


# ============================================================================
# #3 Motif Memory
# ============================================================================
class MotifMemoryStore:
    """#3 Bộ nhớ motif cục bộ (JSON, không cần thư viện ngoài)."""

    def __init__(self, path: str | Path = "./studio_data/motifs.json",
                 max_items: int = 128):
        self.path = Path(path)
        self.max_items = int(max_items)
        self.items: List[Dict] = []
        self._load()

    def _load(self):
        if not self.path.exists():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                self.items = data[-self.max_items:]
        except Exception:
            self.items = []

    def _save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self.items[-self.max_items:], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def check_duplicate(self, notes: Sequence[NoteTuple],
                        threshold: float = 0.85) -> Tuple[bool, float]:
        contour = _compute_contour(notes)
        if not contour or not self.items:
            return False, 0.0
        best_sim = max(
            (_contour_similarity(contour, it.get("contour", [])) for it in self.items),
            default=0.0,
        )
        return best_sim >= threshold, round(best_sim, 3)

    def ensure_novel(self, notes: Sequence[NoteTuple],
                     threshold: float = 0.85) -> Tuple[List[NoteTuple], Optional[str]]:
        """Nếu trùng > threshold thì tự động biến tấu; trả về (notes_moi, ten_bien_tau)."""
        is_dup, _sim = self.check_duplicate(notes, threshold=threshold)
        if not is_dup:
            return list(notes), None
        variants = MotifVariations.generate_all(notes, max_variants=6)
        best_name, best_notes, best_sim = None, list(notes), 1.0
        for name, vnotes in variants.items():
            _, sim = self.check_duplicate(vnotes, threshold=threshold)
            if sim < best_sim:
                best_sim = sim
                best_name = name
                best_notes = vnotes
        return best_notes, best_name

    def record(self, notes: Sequence[NoteTuple], label: str = ""):
        if not notes:
            return
        self.items.append({
            "fp": _fingerprint(notes),
            "label": label,
            "contour": _compute_contour(notes),
            "created_at": datetime.now().isoformat(timespec="seconds"),
        })
        self.items = self.items[-self.max_items:]
        self._save()


# ============================================================================
# #12 Session Persistence
# ============================================================================
class SessionStore:
    """#12 Lưu / khôi phục / liệt kê phiên sáng tác bằng JSON."""

    def __init__(self, root: str | Path = "./studio_data/sessions"):
        self.root = Path(root)

    def save(self, session_id: str, idea: str, spec, seed: Optional[int] = None,
             prompt: Optional[List[int]] = None,
             result: Optional[Dict] = None) -> Path:
        self.root.mkdir(parents=True, exist_ok=True)
        spec_dict = asdict(spec) if is_dataclass(spec) else dict(vars(spec))
        payload = {
            "session_id": session_id,
            "updated_at": datetime.now().isoformat(timespec="seconds"),
            "idea": idea,
            "spec": spec_dict,
            "seed": seed if seed is not None else spec_dict.get("seed", 42),
            "prompt": prompt or [],
            "result": result or {},
        }
        out = self.root / f"{session_id}.json"
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return out

    def load(self, session_id_or_path: str | Path) -> Dict:
        p = Path(session_id_or_path)
        if not p.exists():
            p = self.root / f"{session_id_or_path}.json"
        return json.loads(p.read_text(encoding="utf-8"))

    def list_sessions(self, limit: int = 20) -> List[Dict]:
        if not self.root.exists():
            return []
        files = sorted(self.root.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True)
        out = []
        for f in files[:limit]:
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                out.append({
                    "session_id": data.get("session_id", f.stem),
                    "updated_at": data.get("updated_at", ""),
                    "idea": data.get("idea", ""),
                    "path": str(f),
                })
            except Exception:
                continue
        return out


# ============================================================================
# #13 Local-First Delta Sync Manifest
# ============================================================================
class DeltaSyncManifest:
    """#13 So sánh local với trạng thái đồng bộ trước để chỉ upload file mới/đổi."""

    def __init__(self, state_path: str | Path = "./studio_data/sync_state.json"):
        self.state_path = Path(state_path)

    @staticmethod
    def _file_sha1(path: Path, max_bytes: int = 64 * 1024 * 1024) -> str:
        # Với file >64MB (checkpoint), dùng size + mtime + đầu/cuối 1MB để nhanh trên điện thoại
        sz = path.stat().st_size
        h = hashlib.sha1()
        h.update(str(sz).encode("utf-8"))
        with open(path, "rb") as f:
            if sz <= max_bytes:
                while True:
                    chunk = f.read(1024 * 1024)
                    if not chunk:
                        break
                    h.update(chunk)
            else:
                h.update(f.read(1024 * 1024))
                f.seek(max(0, sz - 1024 * 1024))
                h.update(f.read(1024 * 1024))
        return h.hexdigest()

    def scan_delta(self, target_dir: str | Path,
                   extensions: Tuple[str, ...] = (".mid", ".mp3", ".json", ".csv")) -> Dict:
        root = Path(target_dir)
        prev: Dict[str, Dict] = {}
        if self.state_path.exists():
            try:
                prev = json.loads(self.state_path.read_text(encoding="utf-8"))
            except Exception:
                prev = {}

        new_state: Dict[str, Dict] = {}
        to_upload: List[str] = []
        if root.exists():
            for p in sorted(root.rglob("*")):
                if not p.is_file() or p.suffix.lower() not in extensions:
                    continue
                rel = str(p.relative_to(root))
                sig = {
                    "size": p.stat().st_size,
                    "mtime": round(p.stat().st_mtime, 2),
                    "hash": self._file_sha1(p),
                }
                new_state[rel] = sig
                old = prev.get(rel)
                if not old or old.get("hash") != sig["hash"]:
                    to_upload.append(str(p))

        return {
            "total_scanned": len(new_state),
            "delta_count": len(to_upload),
            "to_upload": to_upload,
            "state": new_state,
        }

    def mark_synced(self, state: Dict[str, Dict]):
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.state_path.write_text(
            json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8"
        )


# ============================================================================
# #18 Lightweight SQLite Mobile Dashboard
# ============================================================================
class DashboardStore:
    """#18 Bảng thống kê SQLite siêu nhẹ (< 1MB) theo dõi tiến bộ sáng tác."""

    def __init__(self, db_path: str | Path = "./studio_data/dashboard.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(str(self.db_path))

    def _init_db(self):
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS generations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    idea TEXT,
                    score REAL,
                    duration_sec REAL,
                    elapsed_sec REAL,
                    midi_path TEXT,
                    verdict TEXT,
                    seed INTEGER
                )
                """
            )
            conn.commit()

    def record(self, idea: str, score: float, duration_sec: float = 0.0,
               elapsed_sec: float = 0.0, midi_path: str = "",
               verdict: str = "PASS", seed: int = 42):
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO generations
                (created_at, idea, score, duration_sec, elapsed_sec, midi_path, verdict, seed)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    datetime.now().isoformat(timespec="seconds"),
                    str(idea),
                    float(score),
                    float(duration_sec),
                    float(elapsed_sec),
                    str(midi_path),
                    str(verdict),
                    int(seed),
                ),
            )
            conn.commit()

    def summary(self) -> Dict:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*), COALESCE(AVG(score), 0), COALESCE(AVG(elapsed_sec), 0) FROM generations"
            ).fetchone()
            top3 = conn.execute(
                "SELECT idea, score, duration_sec, midi_path, created_at "
                "FROM generations ORDER BY score DESC, id DESC LIMIT 3"
            ).fetchall()
        return {
            "total_songs": int(row[0]),
            "avg_score": round(float(row[1]), 1),
            "avg_elapsed_sec": round(float(row[2]), 2),
            "top3": [
                {
                    "idea": r[0],
                    "score": round(float(r[1]), 1),
                    "duration_sec": round(float(r[2]), 1),
                    "midi_path": r[3],
                    "created_at": r[4],
                }
                for r in top3
            ],
        }

    def render(self):
        from . import ui
        from .ui import C

        st = self.summary()
        ui.header("DASHBOARD · THỐNG KÊ CỤC BỘ", "📊", C.BRIGHT_CYAN)
        ui.key_value("Tổng số bài", str(st["total_songs"]))
        ui.key_value("Điểm trung bình", f"{st['avg_score']:.1f}/100")
        ui.key_value("Thời gian TB", f"{st['avg_elapsed_sec']:.2f}s")
        if st["top3"]:
            print()
            rows = [
                [f"#{i + 1}", f"{t['score']:.1f}", f"{t['duration_sec']:.1f}s", (t["idea"] or "")[:36]]
                for i, t in enumerate(st["top3"])
            ]
            ui.table(["Hạng", "Score", "Dur", "Ý tưởng"], rows,
                     col_widths=[6, 7, 7, 38], color=C.CYAN)
