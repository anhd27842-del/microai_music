"""conditioning.py - Prompt conditioning & scale logits processor (v19.0).

Thiết kế an toàn:
  * Không import torch hay microai_music ở top-level để chạy được cả chế độ FALLBACK thuần Python.
  * Dùng KEY_ROOTS / SCALES từ music_engine.constants để tính đúng pitch class của thang âm.
  * Hỗ trợ cả tok.vocab (REMI Pitch_XX) lẫn decoder.map fallback.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Set

from .constants import KEY_ROOTS, SCALES

# Default token IDs (khớp với microai_music.py)
DEFAULT_BOS_ID = 1
DEFAULT_EOS_ID = 2

MOOD_MAP: Dict[str, int] = {
    "vui": 8192, "tươi sáng": 8192,
    "buồn": 8193, "mưa": 8193, "đêm": 8193, "u sầu": 8193,
    "sôi động": 8194, "boss": 8194, "dồn dập": 8194, "chiến": 8194, "rock": 8194,
    "thư giãn": 8195, "chill": 8195, "nhẹ nhàng": 8195, "lofi": 8195,
    "epic": 8196, "hào hùng": 8196, "kịch tính": 8196,
    "huyền bí": 8197,
    "lãng mạn": 8198, "neutral": 8198, "cổ điển": 8198, "jazz": 8198, "blues": 8198,
}

KEY_MAP: Dict[str, int] = {
    "C": 8200, "Am": 8201, "Dm": 8202, "Em": 8203,
    "F": 8204, "G": 8205, "Bm": 8206, "A": 8207,
}

BPM_MAP: Dict[int, int] = {
    60: 8208, 80: 8209, 100: 8210, 120: 8211,
    140: 8212, 160: 8213, 180: 8214, 200: 8215,
}

STRUCT_MAP: Dict[str, int] = {
    "pop": 8216, "ballad": 8217, "edm": 8218,
    "classical": 8219, "jazz": 8220,
}

INST_MAP: Dict[str, int] = {
    "piano": 8221, "epiano": 8221, "synth": 8222,
    "strings": 8223, "guitar": 8224, "pad": 8225,
    "organ": 8226,
}


def _get_bos_id() -> int:
    try:
        from microai_music import BOS_ID
        return int(BOS_ID)
    except Exception:
        return DEFAULT_BOS_ID


def get_scale_pitch_classes(key: str, scale_type: str) -> Set[int]:
    """Trả về tập pitch class (0..11) thuộc tông & thang âm."""
    root = KEY_ROOTS.get(key, 60) % 12
    intervals = SCALES.get(scale_type, SCALES["major"])
    return {(root + i) % 12 for i in intervals}


class ConditioningBuilder:
    @staticmethod
    def build_prompt(spec, bos_id: Optional[int] = None) -> List[int]:
        """Trả về list token prompt: [BOS, MOOD, KEY, BPM, STRUCT, INST]."""
        prompt = [int(bos_id) if bos_id is not None else _get_bos_id()]

        mood = str(getattr(spec, "mood", "") or "").lower()
        if mood in MOOD_MAP:
            prompt.append(MOOD_MAP[mood])

        key = getattr(spec, "key", "C")
        if key in KEY_MAP:
            prompt.append(KEY_MAP[key])

        bpm = getattr(spec, "bpm", 120)
        bpm_val = min(BPM_MAP.keys(), key=lambda x: abs(x - bpm))
        prompt.append(BPM_MAP[bpm_val])

        structure = str(getattr(spec, "structure", "") or "").lower()
        if structure in STRUCT_MAP:
            prompt.append(STRUCT_MAP[structure])

        instrument = str(getattr(spec, "instrument", "") or "").lower()
        if instrument in INST_MAP:
            prompt.append(INST_MAP[instrument])

        return prompt

    @staticmethod
    def _collect_banned_pitch_ids(spec, tok=None, decoder=None) -> List[int]:
        """Tìm danh sách token ID của các nốt Pitch nằm ngoài scale."""
        key = getattr(spec, "key", "C")
        scale_type = getattr(spec, "scale_type", None) or getattr(spec, "scale", "major")
        scale_pcs = get_scale_pitch_classes(key, scale_type)

        # Ưu tiên lấy trực tiếp từ tokenizer.vocab (REMI: "Pitch_60" -> tid)
        vocab = getattr(tok, "vocab", None)
        if isinstance(vocab, dict) and vocab:
            banned: List[int] = []
            for name, tid in vocab.items():
                if isinstance(name, str) and name.startswith("Pitch_"):
                    try:
                        pitch_val = int(name.split("_", 1)[1])
                        if pitch_val % 12 not in scale_pcs:
                            banned.append(int(tid))
                    except (ValueError, IndexError):
                        continue
            if banned:
                return sorted(set(banned))

        # Fallback: lấy từ decoder.map (giống ScaleMask)
        dmap = getattr(decoder, "map", None)
        if isinstance(dmap, dict):
            n_start = dmap.get("pitch_start", dmap.get("note_on_start"))
            n_count = dmap.get("pitch_count", dmap.get("note_on_count"))
            if n_start is not None and n_count is not None:
                banned = []
                for p in range(21, min(109, 21 + int(n_count))):
                    if p % 12 not in scale_pcs:
                        banned.append(int(n_start) + (p - 21))
                return banned

        return []

    @classmethod
    def build_scale_processor(cls, spec, tok=None, decoder=None):
        """Tạo logits_processor vectorized để cấm các pitch token ngoài scale."""
        banned_ids = cls._collect_banned_pitch_ids(spec, tok=tok, decoder=decoder)
        if not banned_ids:
            return lambda _idx, logits: logits

        try:
            import torch
            _cache: Dict[str, "torch.Tensor"] = {}

            def processor(_idx, logits):
                dev_key = str(logits.device)
                idx_t = _cache.get(dev_key)
                if idx_t is None:
                    raw = torch.tensor(banned_ids, dtype=torch.long, device=logits.device)
                    idx_t = raw[(raw >= 0) & (raw < logits.size(-1))]
                    _cache[dev_key] = idx_t
                if idx_t.numel() > 0:
                    logits[:, idx_t] = -float("inf")
                return logits

            return processor
        except Exception:
            def processor_py(_idx, logits):
                max_id = logits.size(-1)
                for b in banned_ids:
                    if 0 <= b < max_id:
                        logits[:, b] = -float("inf")
                return logits

            return processor_py
