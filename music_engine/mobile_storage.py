"""
mobile_storage.py - Lưu trữ cục bộ SQLite cho Mobile Offline App (v21.0).

Thuần Python (dùng sqlite3 có sẵn trong stdlib):
  * PromptLibrary  - Lưu / tìm / tái sử dụng prompt hay kèm tag (#buồn, #epic, #lofi...).
  * TrackLibrary   - Tự gắn nhãn (mood, key, bpm, duration, instrument, has_drums, is_loopable)
                     và tìm kiếm nhanh trên điện thoại.
  * SnapshotStore  - Ảnh chụp tự động (spec, seed, model hash) trước khi sinh batch lớn.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import asdict, is_dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Sequence


def _spec_to_dict(spec) -> Dict:
    if spec is None:
        return {}
    if isinstance(spec, dict):
        return dict(spec)
    if is_dataclass(spec):
        return asdict(spec)
    return {k: v for k, v in vars(spec).items() if not k.startswith("_")}


class _SQLiteBase:
    def __init__(self, db_path: str | Path = "./studio_data/mobile_studio.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        raise NotImplementedError


# ============================================================================
# Prompt Library (#15)
# ============================================================================
class PromptLibrary(_SQLiteBase):
    """Lưu các câu lệnh hay (idea + spec + seed + tags) để tái sử dụng 1 click."""

    def _init_db(self):
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS prompts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT,
                    idea TEXT NOT NULL,
                    spec_json TEXT,
                    seed INTEGER DEFAULT 42,
                    tags TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def save(self, idea: str, spec=None, seed: int = 42,
             tags: Sequence[str] = (), title: str = "") -> int:
        norm_tags = ",".join(sorted({t.strip().lstrip("#").lower() for t in tags if t.strip()}))
        spec_json = json.dumps(_spec_to_dict(spec), ensure_ascii=False)
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO prompts (title, idea, spec_json, seed, tags, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    title or idea[:48],
                    idea,
                    spec_json,
                    int(seed),
                    norm_tags,
                    datetime.now().isoformat(timespec="seconds"),
                ),
            )
            conn.commit()
            return int(cur.lastrowid)

    def search(self, query: str = "", tag: str = "", limit: int = 20) -> List[Dict]:
        clauses: List[str] = []
        params: List = []
        if query.strip():
            clauses.append("(idea LIKE ? OR title LIKE ? OR tags LIKE ?)")
            like = f"%{query.strip()}%"
            params.extend([like, like, like])
        if tag.strip():
            clauses.append("tags LIKE ?")
            params.append(f"%{tag.strip().lstrip('#').lower()}%")
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM prompts {where} ORDER BY id DESC LIMIT ?"
        params.append(int(limit))
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        out = []
        for r in rows:
            out.append({
                "id": r["id"],
                "title": r["title"],
                "idea": r["idea"],
                "spec": json.loads(r["spec_json"] or "{}"),
                "seed": r["seed"],
                "tags": [t for t in (r["tags"] or "").split(",") if t],
                "created_at": r["created_at"],
            })
        return out

    def delete(self, prompt_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM prompts WHERE id = ?", (int(prompt_id),))
            conn.commit()
            return cur.rowcount > 0


# ============================================================================
# Auto Tagging & Search (#21)
# ============================================================================
class TrackLibrary(_SQLiteBase):
    """Tự gắn nhãn và tìm kiếm nhanh thư viện nhạc đã sinh trên điện thoại."""

    def _init_db(self):
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tracks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT,
                    idea TEXT,
                    mood TEXT,
                    music_key TEXT,
                    bpm INTEGER,
                    duration_sec REAL,
                    instrument TEXT,
                    groove TEXT,
                    has_drums INTEGER,
                    is_loopable INTEGER,
                    score REAL,
                    midi_path TEXT,
                    tags TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    @staticmethod
    def auto_tags(spec, duration_sec: float = 0.0, has_drums: bool = False,
                  is_loopable: bool = False) -> List[str]:
        tags = set()
        mood = (getattr(spec, "mood", "") or "").strip().lower()
        key = (getattr(spec, "key", "") or "").strip()
        inst = (getattr(spec, "instrument", "") or "").strip().lower()
        groove = (getattr(spec, "groove", "") or "").strip().lower()
        bpm = int(getattr(spec, "bpm", 120) or 120)
        if mood and mood != "neutral":
            tags.add(mood)
        if key:
            tags.add(key.lower())
        if inst:
            tags.add(inst)
        if groove:
            tags.add(groove)
        if has_drums:
            tags.add("drums")
        if is_loopable:
            tags.add("loop")
        if bpm < 85:
            tags.add("slow")
        elif bpm > 128:
            tags.add("fast")
        if duration_sec and duration_sec <= 16.0:
            tags.add("short")
        return sorted(tags)

    def record(self, spec, midi_path: str, score: float = 0.0,
               duration_sec: float = 0.0, has_drums: bool = False,
               is_loopable: bool = False, title: str = "") -> int:
        tags = self.auto_tags(spec, duration_sec=duration_sec,
                              has_drums=has_drums, is_loopable=is_loopable)
        idea = getattr(spec, "idea", "") or ""
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO tracks
                (title, idea, mood, music_key, bpm, duration_sec, instrument, groove,
                 has_drums, is_loopable, score, midi_path, tags, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    title or idea[:48] or Path(midi_path).stem,
                    idea,
                    (getattr(spec, "mood", "") or "").lower(),
                    getattr(spec, "key", "C"),
                    int(getattr(spec, "bpm", 120)),
                    float(duration_sec or getattr(spec, "duration_sec", 0.0)),
                    (getattr(spec, "instrument", "piano") or "").lower(),
                    (getattr(spec, "groove", "") or "").lower(),
                    1 if has_drums else 0,
                    1 if is_loopable else 0,
                    float(score),
                    str(midi_path),
                    ",".join(tags),
                    datetime.now().isoformat(timespec="seconds"),
                ),
            )
            conn.commit()
            return int(cur.lastrowid)

    def search(self, mood: str = "", instrument: str = "", music_key: str = "",
               bpm_min: Optional[int] = None, bpm_max: Optional[int] = None,
               max_duration: Optional[float] = None,
               has_drums: Optional[bool] = None,
               tag: str = "", limit: int = 30) -> List[Dict]:
        clauses: List[str] = []
        params: List = []
        if mood:
            clauses.append("mood LIKE ?")
            params.append(f"%{mood.strip().lower()}%")
        if instrument:
            clauses.append("instrument = ?")
            params.append(instrument.strip().lower())
        if music_key:
            clauses.append("music_key = ?")
            params.append(music_key.strip())
        if bpm_min is not None:
            clauses.append("bpm >= ?")
            params.append(int(bpm_min))
        if bpm_max is not None:
            clauses.append("bpm <= ?")
            params.append(int(bpm_max))
        if max_duration is not None:
            clauses.append("duration_sec <= ?")
            params.append(float(max_duration))
        if has_drums is not None:
            clauses.append("has_drums = ?")
            params.append(1 if has_drums else 0)
        if tag:
            clauses.append("tags LIKE ?")
            params.append(f"%{tag.strip().lstrip('#').lower()}%")
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM tracks {where} ORDER BY score DESC, id DESC LIMIT ?"
        params.append(int(limit))
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [
            {
                "id": r["id"],
                "title": r["title"],
                "idea": r["idea"],
                "mood": r["mood"],
                "key": r["music_key"],
                "bpm": r["bpm"],
                "duration_sec": r["duration_sec"],
                "instrument": r["instrument"],
                "groove": r["groove"],
                "has_drums": bool(r["has_drums"]),
                "is_loopable": bool(r["is_loopable"]),
                "score": round(float(r["score"]), 1),
                "midi_path": r["midi_path"],
                "tags": [t for t in (r["tags"] or "").split(",") if t],
                "created_at": r["created_at"],
            }
            for r in rows
        ]


# ============================================================================
# Auto-Recovery Snapshot (#17)
# ============================================================================
class SnapshotStore:
    """Lưu snapshot trạng thái (spec, seed, model hash) trước batch lớn."""

    def __init__(self, root: str | Path = "./studio_data/snapshots"):
        self.root = Path(root)

    @staticmethod
    def file_hash(path: Optional[str | Path]) -> str:
        if not path:
            return ""
        p = Path(path)
        if not p.exists() or not p.is_file():
            return ""
        h = hashlib.sha256()
        sz = p.stat().st_size
        h.update(str(sz).encode("utf-8"))
        with open(p, "rb") as f:
            h.update(f.read(1024 * 1024))
        return h.hexdigest()[:16]

    def save(self, label: str, spec, seed: int = 42,
             model_path: Optional[str | Path] = None,
             extra: Optional[Dict] = None) -> Path:
        self.root.mkdir(parents=True, exist_ok=True)
        payload = {
            "label": label,
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "seed": int(seed),
            "model_hash": self.file_hash(model_path),
            "spec": _spec_to_dict(spec),
            "extra": extra or {},
        }
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out = self.root / f"snap_{ts}_{label}.json"
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return out

    def latest(self) -> Optional[Dict]:
        if not self.root.exists():
            return None
        files = sorted(self.root.glob("snap_*.json"), key=lambda x: x.stat().st_mtime, reverse=True)
        if not files:
            return None
        try:
            return json.loads(files[0].read_text(encoding="utf-8"))
        except Exception:
            return None
