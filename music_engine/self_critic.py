"""SelfCritic - đánh giá từng section sau khi sinh."""
try:
    from microai_music import PitchContourSimilarity
except Exception:
    class PitchContourSimilarity:  # type: ignore[no-redef]
        @staticmethod
        def compute(notes, window=16):
            ordered = sorted(notes, key=lambda n: n[0])
            out = []
            for i in range(1, min(window, len(ordered))):
                d = ordered[i][2] - ordered[i - 1][2]
                out.append(1 if d > 0 else (-1 if d < 0 else 0))
            return out

        @staticmethod
        def similarity(a, b):
            m = min(len(a), len(b))
            return (sum(1 for i in range(m) if a[i] == b[i]) / m) if m else 0.0


class SelfCritic:
    @staticmethod
    def evaluate_section(new_tokens, prev_tokens, target_beats, decoder):
        if not new_tokens:
            return {"ok": False, "reason": "empty", "repeat_ratio": 0.0}

        def ngrams(seq, n=3):
            return set(tuple(seq[i:i + n]) for i in range(len(seq) - n + 1))

        new_ng = ngrams(new_tokens[-256:], 3) if len(new_tokens) >= 3 else set()
        prev_ng = ngrams(prev_tokens[-256:], 3) if len(prev_tokens) >= 3 else set()
        overlap = (len(new_ng & prev_ng) / max(1, len(new_ng))
                   if (new_ng and prev_ng) else 0.0)

        notes = decoder.extract_notes(new_tokens)
        beats = decoder.notes_total_beats(new_tokens) if notes else 0.0
        density_ratio = (len(notes) / max(1.0, beats)) if beats > 0 else 0

        new_contour = PitchContourSimilarity.compute(notes, 16)
        prev_notes = decoder.extract_notes(prev_tokens)
        prev_contour = PitchContourSimilarity.compute(prev_notes, 16)
        contour_sim = PitchContourSimilarity.similarity(new_contour, prev_contour)

        ok = True
        issues = []
        if overlap > 0.6:
            ok = False
            issues.append(f"Lặp token ({overlap*100:.0f}%)")
        if contour_sim > 0.75:
            ok = False
            issues.append(f"Lặp quãng ({contour_sim*100:.0f}%)")
        if density_ratio < 0.5:
            issues.append(f"Mật độ thấp ({density_ratio:.2f}/beat)")
        if beats < target_beats * 0.5:
            ok = False
            issues.append(f"Thiếu độ dài ({beats:.1f})")

        return {
            "ok": ok,
            "repeat_ratio": overlap,
            "contour_sim": contour_sim,
            "density_ratio": density_ratio,
            "beats": beats,
            "issues": issues,
        }

    @staticmethod
    def decide_fix(evaluation, context):
        fixes = {}
        if evaluation.get("contour_sim", 0) > 0.75:
            fixes["motif_transform"] = True
            fixes["note"] = "Biến tấu motif (transpose/invert) thay vì tăng rep_penalty"
        elif evaluation.get("repeat_ratio", 0) > 0.6:
            fixes["motif_transform"] = True
            fixes["temp_mult"] = 0.95
            fixes["note"] = "Biến tấu motif + giảm nhẹ temp"
        elif evaluation.get("density_ratio", 1.0) < 0.5:
            fixes["motif_transform"] = True
            fixes["note"] = "Tăng mật độ qua biến tấu motif"
        elif evaluation.get("beats", 999) < context.get("target_beats", 999) * 0.5:
            fixes["chunk_size_mult"] = 1.4
            fixes["note"] = "Sinh thêm token"
        return fixes