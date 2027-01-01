"""composer.py - FIXED 18.5: chống collapse vào duration."""
import torch
import random
from .adaptive_chunk import AdaptiveChunkSizer
from .scale_mask import ScaleMask
from .self_critic import SelfCritic


class Composer:
    MAX_CHUNKS_PER_SECTION = 8
    MAX_BEAT_PER_CHUNK = 16.0
    INITIAL_CHUNK_TOKENS = 64
    MAX_CONSECUTIVE_BARS = 2
    MAX_CONSECUTIVE_DURS = 3         # FIX 18.5: chống duration liên tiếp
    MIN_BEAT_DELTA = 0.25
    MAX_EMPTY_CHUNKS = 2
    MAX_FALLBACK_RATIO = 0.5

    def __init__(self, model, tok, decoder, spec, bos_id, eos_id, device,
                 seed_val, plan=None, novelty_tracker=None,
                 parent_melody=None, parent_fingerprint=""):
        self.model = model
        self.tok = tok
        self.decoder = decoder
        self.spec = spec
        self.bos_id = bos_id
        self.eos_id = eos_id
        self.device = device
        self.seed_val = seed_val
        self.plan = plan
        self.novelty_tracker = novelty_tracker
        self.parent_melody = list(parent_melody) if parent_melody else []
        self.parent_fingerprint = parent_fingerprint
        self.scale_mask = ScaleMask(spec, decoder) if spec.use_scale_constraint else None
        self.critic_log = []
        self.section_contours = {}

        # Lấy token IDs
        self._bar_id = decoder.map.get("bar_id", 4)
        self._dur_start = decoder.map.get("dur_start", 125)
        self._dur_count = decoder.map.get("dur_count", 64)
        self._dur_end = self._dur_start + self._dur_count - 1
        self._pitch_start = decoder.map.get(
            "pitch_start", decoder.map.get("note_on_start", 5))
        self._pitch_count = decoder.map.get(
            "pitch_count", decoder.map.get("note_on_count", 88))
        self._pitch_end = self._pitch_start + self._pitch_count - 1

        self._total_chunks = 0
        self._fallback_chunks = 0
        self._model_healthy = True

        # v19.0: Conditioning prompt & scale logits processor
        self._logits_processors = []
        if spec.use_scale_constraint:
            try:
                from .conditioning import ConditioningBuilder
                proc = ConditioningBuilder.build_scale_processor(spec, tok=tok, decoder=decoder)
                self._logits_processors.append(proc)
            except Exception:
                if self.scale_mask is not None:
                    self._logits_processors.append(self.scale_mask.make_processor())

    # ------------------------------------------------------------------
    def _gen_chunk(self, idx, temp, chunk_size, rep_mult=1.0, past_kv=None):
        """Generate với lower temperature + rep cao hơn + scale mask + KV-cache."""
        rep = self.spec.rep_penalty * rep_mult

        # FIX 18.5: temperature thấp hơn để tránh collapse
        temp = min(temp, 0.7)  # cap ở 0.7

        kwargs = dict(
            max_new_tokens=chunk_size,
            temperature=temp,
            top_p=min(self.spec.top_p, 0.9),   # cap top_p
            top_k=min(self.spec.top_k, 40),    # cap top_k
            rep_penalty=rep,
            banned_tokens=[0, self.eos_id, 3],
            stop_tokens=[self.eos_id],
            logits_processor=self._logits_processors or None,
            past_kv=past_kv,
            use_kv_cache=True,
        )
        try:
            return self.model.generate(idx, **kwargs)
        except TypeError:
            kwargs.pop("use_kv_cache", None)
            try:
                return self.model.generate(idx, **kwargs)
            except TypeError:
                kwargs.pop("past_kv", None)
                kwargs.pop("logits_processor", None)
                return self.model.generate(idx, **kwargs)
        except Exception as e:
            print(f"     ⚠️ generate lỗi: {e}")
            return [], past_kv

    # ------------------------------------------------------------------
    def _real_duration_beats(self, tokens):
        return self.decoder.notes_total_beats(tokens)

    # ------------------------------------------------------------------
    def _sanitize_gen_tokens(self, gen_tokens, max_bars=MAX_CONSECUTIVE_BARS):
        """FIX 18.5: loại bar token + duration token dư thừa."""
        out = []
        consec_bars = 0
        consec_durs = 0

        for t in gen_tokens:
            t = int(t)

            if t == self._bar_id:
                consec_bars += 1
                consec_durs = 0
                if consec_bars <= max_bars:
                    out.append(t)
            elif self._dur_start <= t <= self._dur_end:
                consec_durs += 1
                consec_bars = 0
                if consec_durs <= self.MAX_CONSECUTIVE_DURS:
                    out.append(t)
            else:
                consec_bars = 0
                consec_durs = 0
                out.append(t)

        # Nếu toàn bộ là bar hoặc toàn dur → trả rỗng để retry
        if not out:
            return []
        if all(t == self._bar_id for t in out):
            return []
        if all(self._dur_start <= t <= self._dur_end for t in out):
            return []
        return out

    # ------------------------------------------------------------------
    def _trim_tokens_to_beats(self, tokens, target_beats, min_tokens=16):
        trimmed = list(tokens)
        while len(trimmed) > min_tokens:
            beats = self.decoder.notes_total_beats(trimmed)
            if beats <= target_beats * 1.35:
                break
            cut = max(4, len(trimmed) // 4)
            trimmed = trimmed[:-cut]
        return trimmed

    # ------------------------------------------------------------------
    def _has_notes(self, tokens):
        notes = self.decoder.extract_notes(tokens)
        return len(notes) > 0

    # ------------------------------------------------------------------
    def _has_pitch(self, tokens):
        """FIX 18.5: kiểm tra có pitch token (không chỉ duration)."""
        for t in tokens:
            if self._pitch_start <= int(t) <= self._pitch_end:
                return True
        return False

    # ------------------------------------------------------------------
    def _fallback_note_tokens(self, pitch_offset=0):
        """FIX 18.5: fallback note đầy đủ (pitch + vel + dur + pos)."""
        m = self.decoder.map
        pitch = 60 + pitch_offset
        pitch = max(21, min(108, pitch))
        base_pitch = m.get("pitch_start", 5) + (pitch - 21)
        base_vel = m.get("vel_start", 93) + 16
        base_dur = m.get("dur_start", 125) + 4
        base_pos = m.get("pos_start", 189)
        return [int(base_pos), int(base_pitch), int(base_vel), int(base_dur)]

    # ------------------------------------------------------------------
    def _section_header_tokens(self, sec_name, sec_idx):
        """FIX 18.5: header đầy đủ hơn."""
        try:
            from microai_music import SECTION_TOKENS
            header = []
            if sec_name in SECTION_TOKENS:
                header.append(SECTION_TOKENS[sec_name])
            header.append(self._bar_id)
            # Thêm pitch mồi để model biết bắt đầu (C4 = MIDI 60 → offset 60-21)
            header.append(self._pitch_start + (60 - 21))  # C4
            header.append(self._dur_start + 4)
            return header
        except Exception:
            return [self._bar_id]

    # ------------------------------------------------------------------
    def compose(self):
        spec = self.spec
        all_tokens = []

        # v19.0: prompt có điều kiện [BOS, MOOD, KEY, BPM, STRUCT, INST] + bar/pitch mồi
        try:
            from .conditioning import ConditioningBuilder
            cond_prompt = ConditioningBuilder.build_prompt(spec, bos_id=self.bos_id)
        except Exception:
            cond_prompt = [self.bos_id]
        init = cond_prompt + [
            self._bar_id,
            self._pitch_start + (60 - 21),    # C4
            self._dur_start + 4,
        ]
        current_idx = torch.tensor([init], device=self.device, dtype=torch.long)
        current_beat = 0.0
        prev_section_tokens = []
        prev_section_notes = []
        section_counters = {}
        total_target_beats = spec.duration_sec * (spec.bpm / 60.0)
        fallback_pitch_counter = 0

        for sec_idx, (sec_name, sec_ratio) in enumerate(spec.sections):
            target_beats = total_target_beats * sec_ratio
            if current_beat >= total_target_beats * 1.02:
                break

            section_counters[sec_name] = section_counters.get(sec_name, 0) + 1
            section_occurrence = section_counters[sec_name] - 1

            dyn_delta = {
                "intro": -0.15, "verse": -0.05, "chorus": +0.05,
                "build": 0.0, "drop": +0.10, "break": -0.10,
            }.get(sec_name, 0)
            sec_temp = max(0.5, min(0.85,
                spec.temperature + dyn_delta * spec.energy))
            sec_density = spec.density * {
                "intro": 0.7, "chorus": 1.1, "drop": 1.2,
                "break": 0.8, "outro": 0.6,
            }.get(sec_name, 1.0)
            print(f"  🎬 [{sec_name.upper():9s}#{section_occurrence}] "
                  f"~{target_beats*60/spec.bpm:.1f}s | T={sec_temp:.2f}")

            sec_start_beat = current_beat
            chunk_n = 0
            rep_mult = 1.0
            stuck_count = 0
            empty_chunk_count = 0
            prev_beat = current_beat

            section_header = self._section_header_tokens(sec_name, sec_idx)
            if sec_idx > 0 and section_header:
                current_idx = torch.tensor([section_header],
                                            device=self.device, dtype=torch.long)
                past_kv = None
            else:
                past_kv = None

            while (current_beat - sec_start_beat) < target_beats \
                    and chunk_n < self.MAX_CHUNKS_PER_SECTION:
                chunk_n += 1
                self._total_chunks += 1
                needed_beats = target_beats - (current_beat - sec_start_beat)

                if len(all_tokens) == 0:
                    chunk_size = self.INITIAL_CHUNK_TOKENS
                else:
                    beats_per_token = max(
                        0.05, current_beat / max(1, len(all_tokens)))
                    chunk_size = AdaptiveChunkSizer.compute(
                        min(needed_beats, self.MAX_BEAT_PER_CHUNK),
                        beats_per_token, sec_density)

                gen, past_kv = self._gen_chunk(
                    current_idx, sec_temp, chunk_size,
                    rep_mult=rep_mult, past_kv=past_kv)

                gen = self._sanitize_gen_tokens(gen)

                # FIX 18.5: kiểm tra có pitch thật
                has_notes = self._has_notes(gen)
                has_pitch = self._has_pitch(gen)

                if not gen or not has_notes or not has_pitch:
                    empty_chunk_count += 1
                    print(f"     ⚠️ Chunk {chunk_n}: "
                          f"notes={has_notes}, pitch={has_pitch} "
                          f"(empty {empty_chunk_count}/{self.MAX_EMPTY_CHUNKS})")
                    if empty_chunk_count >= self.MAX_EMPTY_CHUNKS:
                        fallback_pitch_counter += 1
                        pitch_off = ((fallback_pitch_counter * 2) % 12) - 6
                        gen = self._fallback_note_tokens(pitch_off)
                        self._fallback_chunks += 1
                        print(f"     🔧 Fallback note (pitch_off={pitch_off})")
                        empty_chunk_count = 0
                    else:
                        sec_temp = min(0.9, sec_temp + 0.05)
                        rep_mult *= 1.1
                        continue

                combined = all_tokens + gen
                new_beat = self._real_duration_beats(combined)
                if (new_beat - prev_beat) > self.MAX_BEAT_PER_CHUNK * 2:
                    print(f"     ⚠️ Beat nhảy vọt ({new_beat - prev_beat:.1f}) → trim")
                    gen = self._trim_tokens_to_beats(gen, needed_beats)
                    combined = all_tokens + gen
                    new_beat = self._real_duration_beats(combined)

                all_tokens.extend(gen)
                delta_beat = new_beat - prev_beat

                if delta_beat < self.MIN_BEAT_DELTA:
                    stuck_count += 1
                    print(f"     ⚠️ Stuck {stuck_count}/2")
                    if stuck_count >= 2:
                        print(f"     🛑 Dừng section {sec_name}")
                        break
                    sec_temp = min(0.9, sec_temp + 0.05)
                    rep_mult *= 1.1
                else:
                    stuck_count = 0

                prev_beat = new_beat
                current_beat = new_beat
                dur_sec = current_beat * (60.0 / spec.bpm)
                print(f"     Chunk {chunk_n} | Tổng: {dur_sec:.1f}s | "
                      f"Δbeat={delta_beat:.1f}")

                current_idx = torch.cat(
                    [current_idx,
                     torch.tensor([gen], device=self.device, dtype=torch.long)],
                    dim=1)

            prev_section_tokens = all_tokens[-max(1, len(all_tokens)):]
            prev_section_notes = self.decoder.extract_notes(prev_section_tokens)
            if prev_section_notes and self.novelty_tracker:
                self.novelty_tracker.record(prev_section_notes)

        if not self._model_healthy or (
                self._total_chunks > 0 and
                self._fallback_chunks / self._total_chunks > 0.3):
            print(f"\n  🚨 MODEL HEALTH: fallback "
                  f"{self._fallback_chunks}/{self._total_chunks} chunks")

        return all_tokens