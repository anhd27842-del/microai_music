"""VoiceLeading - dẫn hợp âm mượt."""


class VoiceLeading:
    @staticmethod
    def invert_chord(chord):
        return chord[1:] + [chord[0] + 12] if len(chord) >= 2 else chord

    @staticmethod
    def voice_chord(chord, prev=None):
        base = sorted(set([(p % 12) + 48 for p in chord]))
        if not base or prev is None:
            return base
        best, best_cost = base, float("inf")
        for shift in range(-2, 3):
            cand = [p + shift * 12 for p in base]
            if any(p < 36 or p > 84 for p in cand):
                continue
            if len(prev) == len(cand):
                cost = sum(abs(a - b) for a, b in zip(prev, cand))
            else:
                cost = sum(abs(cand[i] - prev[i % len(prev)])
                           for i in range(len(cand)))
            if cost < best_cost:
                best_cost, best = cost, cand
        return best