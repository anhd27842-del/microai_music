"""AdaptiveChunkSizer - ước lượng số token cần sinh."""


class AdaptiveChunkSizer:
    @staticmethod
    def compute(target_beats_remaining, beats_per_token_est, density,
                min_tokens=32, max_tokens=256):
        if target_beats_remaining <= 0:
            return min_tokens
        tokens_needed = int(
            target_beats_remaining / max(beats_per_token_est, 0.01) * density
        )
        return max(min_tokens, min(max_tokens, tokens_needed))