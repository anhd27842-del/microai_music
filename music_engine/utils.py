"""Utility chung: safe_call, sanitize, StateManager."""
import json, re, traceback
from pathlib import Path
from .constants import FALLBACK_SPELL

def safe_call(func, *args, default=None, label="", strict=False, **kwargs):
    try:
        return func(*args, **kwargs)
    except Exception as e:
        print(f"  ⚠️ [{label or func.__name__}] lỗi: {e}")
        if strict:
            traceback.print_exc()
            raise
        return default

def sanitize_idea(text: str) -> str:
    if not text:
        return text
    import unicodedata
    text = unicodedata.normalize("NFC", text)
    text = "".join(ch for ch in text if ch.isprintable() or ch == " ")
    text = re.sub(r"\s+", " ", text).strip()
    for w, r in FALLBACK_SPELL.items():
        text = text.replace(w, r)
    return text

def auto_repair_notes(notes, max_beat=None):
    out = []
    for (s, d, p, v) in notes:
        s2 = max(0.0, float(s))
        d2 = max(0.05, float(d))
        p2 = int(max(21, min(108, int(p))))
        v2 = int(max(20, min(127, int(v))))
        if max_beat is not None and s2 >= max_beat:
            continue
        if max_beat is not None and s2 + d2 > max_beat:
            d2 = max(0.05, max_beat - s2)
        out.append((s2, d2, p2, v2))
    out.sort(key=lambda n: n[0])
    return out

class StateManager:
    def __init__(self, state_file: Path):
        self.state_file = state_file
        self.state = self._load()

    def _load(self):
        if self.state_file.exists():
            try:
                return json.loads(self.state_file.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {"best_score": 0.0, "best_config": {}, "runs": 0}

    def save(self):
        try:
            self.state_file.write_text(
                json.dumps(self.state, ensure_ascii=False, indent=2),
                encoding="utf-8")
        except Exception as e:
            print(f"  ⚠️ Không lưu được state: {e}")

    def update(self, score, config):
        self.state["runs"] = self.state.get("runs", 0) + 1
        is_best = score > self.state.get("best_score", 0.0)
        if is_best:
            self.state["best_score"] = score
            self.state["best_config"] = config
        self.save()
        return is_best