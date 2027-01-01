"""scale_mask.py - FIXED 18.5: hỗ trợ cả old và new decoder map."""
import torch


class ScaleMask:
    def __init__(self, spec, decoder):
        self.spec = spec
        self.decoder = decoder
        self.map = decoder.map

        # FIX: alias cho cả tên cũ và tên mới
        # Old: note_on_start/note_on_count
        # New: pitch_start/pitch_count
        n_start = self._get_start("note_on_start", "pitch_start")
        n_count = self._get_count("note_on_count", "pitch_count")

        if n_start is None or n_count is None:
            raise ValueError(
                f"❌ Không tìm được pitch range trong decoder.map. "
                f"Keys available: {list(self.map.keys())}"
            )

        self.pitch_range = range(n_start, n_start + n_count)
        self.pitch_min = n_start
        self.pitch_max = n_start + n_count - 1

        # Lấy scale
        from .constants import SCALES, KEY_ROOTS
        scale_name = getattr(spec, "scale_type", "major")
        self.scale = SCALES.get(scale_name, SCALES["major"])
        self.root = getattr(spec, "root_pitch", 60)

        # Tính pitch thuộc scale
        self.allowed_pitches = self._compute_allowed_pitches()

        print(f"  ✅ ScaleMask: pitch {self.pitch_min}..{self.pitch_max}, "
              f"scale={scale_name}, {len(self.allowed_pitches)} pitches")

    # ------------------------------------------------------------------
    def _get_start(self, *names):
        """Lấy giá trị start từ nhiều tên có thể."""
        for name in names:
            if name in self.map:
                return self.map[name]
        return None

    def _get_count(self, *names):
        """Lấy giá trị count từ nhiều tên có thể."""
        for name in names:
            if name in self.map:
                return self.map[name]
        return None

    # ------------------------------------------------------------------
    def _compute_allowed_pitches(self):
        """Tính các token pitch thuộc scale."""
        allowed = set()
        for p in range(21, 109):
            # Pitch class trong scale
            pc = (p - self.root) % 12
            if pc in self.scale:
                # Token ID = pitch_start + (p - 21)
                token_id = self.pitch_min + (p - 21)
                if self.pitch_min <= token_id <= self.pitch_max:
                    allowed.add(token_id)
        return allowed

    # ------------------------------------------------------------------
    def make_processor(self):
        """Tạo logits processor để chặn pitch ngoài scale."""
        allowed = self.allowed_pitches
        pitch_min = self.pitch_min
        pitch_max = self.pitch_max

        def processor(input_ids, scores):
            """Mask logits: chặn pitch ngoài scale."""
            # Chỉ mask pitch tokens (không ảnh hưởng token khác)
            for t in range(pitch_min, pitch_max + 1):
                if t not in allowed and t < scores.shape[-1]:
                    scores[:, t] = -float("inf")
            return scores

        return processor

    # ------------------------------------------------------------------
    def make_processor_v2(self):
        """Processor v2: tương thích torch."""
        allowed = self.allowed_pitches
        pitch_min = self.pitch_min
        pitch_max = self.pitch_max

        def processor(input_ids, logits):
            """Logits processor."""
            if logits.dim() == 3:
                logits = logits[0]
            # Mask
            mask = torch.ones(logits.shape[-1], dtype=torch.bool,
                              device=logits.device)
            for t in range(pitch_min, min(pitch_max + 1, logits.shape[-1])):
                if t not in allowed:
                    mask[t] = False
            logits[:, ~mask] = -float("inf")
            return logits

        return processor