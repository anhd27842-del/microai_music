"""VietnameseSpellCorrector - sửa lỗi chính tả tiếng Việt."""
import json
import re
from pathlib import Path
from .constants import FALLBACK_SPELL


class VietnameseSpellCorrector:
    _TOKEN = re.compile(r"[^\W\d_]+", re.UNICODE)

    def __init__(self, dict_path="spell_dict.json"):
        self.single = {}
        self.phrases = {}
        p = Path(__file__).parent.parent / dict_path
        if not p.exists():
            p = Path(dict_path)
        if p.exists():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                self.single = data.get("single_words", {})
                self.phrases = data.get("phrases", {})
                print(f"  ✅ SpellCorrector: {len(self.single)} từ + {len(self.phrases)} cụm")
            except Exception as e:
                print(f"  ⚠️ Không đọc được {dict_path}: {e}")
        else:
            print(f"  ⚠️ Không tìm thấy {dict_path} (chỉ dùng fallback)")

    def correct(self, text):
        if not text:
            return text
        for w, r in FALLBACK_SPELL.items():
            text = text.replace(w, r)
        for wrong in sorted(self.phrases, key=len, reverse=True):
            text = text.replace(wrong, self.phrases[wrong])

        def fix(m):
            w = m.group(0)
            rep = self.single.get(w.lower())
            if not rep:
                return w
            if w.isupper():
                return rep.upper()
            return rep.capitalize() if w[0].isupper() else rep

        return self._TOKEN.sub(fix, text)