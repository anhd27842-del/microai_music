#!/usr/bin/env python3
"""
microai_music.py v8.0 - Fused AdamW, fp16-safe RMSNorm & Fast KV-Cache Edition
Nâng cấp từ v7.1:
  + RMSNorm tính bằng fp32 với eps=1e-5 (ổn định khi train/infer fp16)
  + generate() dùng pre-allocated buffer + vectorized rep_penalty + use_kv_cache
  + Fused AdamW trên CUDA (fallback AdamW thường trên CPU) + --ema-update-every
  + ReplayDataset hỗ trợ seed riêng để tái tạo kết quả (reproducible)
  + SignalState thread-safe tránh lỗi kép khi Ctrl+C
  + tokens_to_midi lọc conditioning tokens (>= 8192) sửa lỗi duration 0.0s
  + Giữ nguyên toàn bộ v7.1: reset-best, LR adaptive, label smoothing,
    EMA, spike guard, atomic save, auto-gz, Drive backup.
"""
import argparse, json, math, os, struct, sys, time, signal, random, copy, gzip, shutil, threading
from pathlib import Path
from typing import List, Optional, Dict, Tuple
from collections import deque

try:
    import numpy as np
except ImportError:
    np = None

try:
    import torch
    import torch.nn as nn
    import torch.nn.functional as F
    from torch.utils.data import Dataset, DataLoader
    HAS_TORCH = True
except ImportError:
    HAS_TORCH = False
    class _StubModule:
        pass
    class _StubNN:
        Module = _StubModule
    class _StubTorch:
        @staticmethod
        def no_grad():
            return lambda fn: fn
    torch = _StubTorch()
    nn = _StubNN()
    Dataset = object
    DataLoader = None

try:
    import bitsandbytes as bnb
    HAS_BNB = True
except ImportError:
    HAS_BNB = False

try:
    import miditok
    from miditok import REMI, TokenizerConfig, TokSequence
    HAS_MIDITOK = True
except ImportError:
    HAS_MIDITOK = False

# ============================================================================
# SPECIAL TOKENS
# ============================================================================
SPECIAL_TOKENS = {"<|pad|>": 0, "<|bos|>": 1, "<|eos|>": 2, "<|unk|>": 3}
PAD_ID = SPECIAL_TOKENS["<|pad|>"]
BOS_ID = SPECIAL_TOKENS["<|bos|>"]
EOS_ID = SPECIAL_TOKENS["<|eos|>"]

CONDITIONING_TOKENS = {
    "<MOOD_HAPPY>": 8192, "<MOOD_SAD>": 8193, "<MOOD_ENERGETIC>": 8194,
    "<MOOD_PEACEFUL>": 8195, "<MOOD_EPIC>": 8196, "<MOOD_TENSE>": 8197,
    "<MOOD_NEUTRAL>": 8198, "<MOOD_MULTI>": 8199,
    "<KEY_C>": 8200, "<KEY_Am>": 8201, "<KEY_Dm>": 8202, "<KEY_Em>": 8203,
    "<KEY_F>": 8204, "<KEY_G>": 8205, "<KEY_Bm>": 8206, "<KEY_A>": 8207,
    "<BPM_60>": 8208, "<BPM_80>": 8209, "<BPM_100>": 8210, "<BPM_120>": 8211,
    "<BPM_140>": 8212, "<BPM_160>": 8213, "<BPM_180>": 8214, "<BPM_200>": 8215,
    "<STRUCT_POP>": 8216, "<STRUCT_BALLAD>": 8217, "<STRUCT_EDM>": 8218,
    "<STRUCT_CLASSICAL>": 8219, "<STRUCT_JAZZ>": 8220,
    "<INST_PIANO>": 8221, "<INST_SYNTH>": 8222, "<INST_STRINGS>": 8223,
    "<INST_GUITAR>": 8224, "<INST_PAD>": 8225, "<INST_ORGAN>": 8226,
    "<SRC_VGMIDI>": 8227, "<SRC_EMOPIA>": 8228, "<SRC_NRGCP>": 8229,
    "<SRC_SLAKH>": 8230,
    "<SRC_CLEAN>": 8231, "<SRC_GROOVE>": 8232,
    "<SRC_MAESTRO>": 8233, "<SRC_SLAKH2100>": 8234,
}
CONDITIONING_IDS = set(CONDITIONING_TOKENS.values())
DEFAULT_VOCAB_SIZE = 8256

SECTION_TOKENS = {
    "intro": 8240, "verse": 8241, "chorus": 8242, "build": 8243,
    "drop": 8244, "break": 8245, "bridge": 8246, "theme": 8247,
    "variation": 8248, "coda": 8249, "outro": 8250,
}


# ============================================================================
# HELPERS
# ============================================================================
def sync_special_ids(tok) -> tuple:
    pad_id, bos_id, eos_id = PAD_ID, BOS_ID, EOS_ID
    if tok is not None:
        pad_id = getattr(tok, "pad_token_id", pad_id)
        bos_id = getattr(tok, "bos_token_id", bos_id)
        eos_id = getattr(tok, "eos_token_id", eos_id)
    return int(pad_id), int(bos_id), int(eos_id)


def make_tokenizer():
    if not HAS_MIDITOK: return None
    try: return REMI(TokenizerConfig())
    except Exception: return None


def load_ckpt(args, device: str = "cpu", use_ema: Optional[bool] = None):
    ck_path = args.ckpt if hasattr(args, "ckpt") else str(args)
    if ck_path.endswith(".gz") and not Path(ck_path).exists():
        ck_path = ck_path[:-3]
    ck = torch.load(ck_path, map_location="cpu", weights_only=False)
    vocab_size = ck.get("vocab_size", DEFAULT_VOCAB_SIZE)
    seq_len = ck.get("seq_len", 1024)
    dim = ck.get("dim", 512)
    layers = ck.get("layers", 8)
    n_heads = ck.get("n_heads", 8)
    n_kv_heads = ck.get("n_kv_heads", n_heads)
    ff_mult = ck.get("ff_mult", 4.0)

    src_key = "model"
    if use_ema is True and "ema" in ck:
        src_key = "ema"
    elif use_ema is None and ck.get("use_ema_for_eval", False) and "ema" in ck:
        src_key = "ema"

    raw_sd = ck[src_key] if src_key in ck else ck["model"]
    state_dict = {k[10:] if k.startswith("_orig_mod.") else k: v
                  for k, v in raw_sd.items()}
    state_dict = {k: (v.float() if v.is_floating_point() else v)
                  for k, v in state_dict.items()}
    model = MicroMusic(
        vocab_size=vocab_size, dim=dim, n_layers=layers,
        n_heads=n_heads, n_kv_heads=n_kv_heads, ff_mult=ff_mult,
        dropout=0.0, max_len=seq_len, theta=10000.0
    )
    model.load_state_dict(state_dict, strict=False)
    model.to(device).eval()
    return model, ck.get("step", 0), vocab_size, ck


def tokens_to_midi(tokens, tok, out_path: str) -> float:
    # Lọc bỏ special tokens (0..3) và conditioning tokens (>=8192)
    valid_tokens = [
        int(t) for t in tokens
        if t not in (0, 2, 3) and 4 <= int(t) < 8192
    ]
    if len(valid_tokens) < 10:
        return 0.0
    if tok is not None:
        try:
            score = tok.decode(TokSequence(ids=valid_tokens))
            if hasattr(score, "tracks") and len(score.tracks) > 0:
                master = score.tracks[0]
                for track in score.tracks[1:]:
                    master.notes.extend(track.notes)
                score.tracks = [master]
            duration = score.end()
            if duration < 1.0:
                print(f"⚠️ Duration quá ngắn ({duration:.3f}s) — bỏ qua")
                return 0.0
            score.dump_midi(out_path)
            return duration
        except Exception as e:
            print(f"⚠️ Lỗi decode MIDI: {e}")
    return 0.0


def jsonl_to_bin(jsonl_path: str, out_bin: str, seq_len: int, vocab_size: int) -> int:
    rows = []
    with open(jsonl_path, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip(): continue
            toks = json.loads(line).get("tokens", [])
            if len(toks) < 2: continue
            fixed = [t if 0 <= t < vocab_size else SPECIAL_TOKENS["<|unk|>"]
                     for t in toks[:seq_len + 1]]
            fixed += [PAD_ID] * (seq_len + 1 - len(fixed))
            rows.append(fixed)
    with open(out_bin, "wb") as f:
        f.write(struct.pack("<QQ", len(rows), seq_len))
        for r in rows:
            f.write(struct.pack(f"<{len(r)}I", *r))
    return len(rows)


# ============================================================================
# MODEL ARCHITECTURE
# ============================================================================
class RMSNorm(nn.Module):
    def __init__(self, dim, eps=1e-5):
        super().__init__()
        self.eps, self.scale = eps, nn.Parameter(torch.ones(dim))
    def forward(self, x):
        x_f = x.float()
        rms = torch.rsqrt(x_f.pow(2).mean(-1, keepdim=True) + self.eps)
        return (x_f * rms * self.scale.float()).to(x.dtype)


class RoPE(nn.Module):
    def __init__(self, dim, max_len=2048, theta=10000.0):
        super().__init__()
        inv = 1.0 / (theta ** (torch.arange(0, dim, 2).float() / dim))
        self.register_buffer("inv_freq", inv, persistent=False)
        self._build(max_len)
    def _build(self, n):
        t = torch.arange(n, dtype=self.inv_freq.dtype, device=self.inv_freq.device)
        emb = torch.cat([torch.outer(t, self.inv_freq)] * 2, dim=-1)
        self.register_buffer("cos_c", emb.cos(), persistent=False)
        self.register_buffer("sin_c", emb.sin(), persistent=False)
    def forward(self, x, offset=0):
        T = x.size(2)
        if offset + T > self.cos_c.size(0): self._build(offset + T)
        cos = self.cos_c[offset:offset + T].to(x.dtype)
        sin = self.sin_c[offset:offset + T].to(x.dtype)
        x1, x2 = x[..., :x.size(-1) // 2], x[..., x.size(-1) // 2:]
        return x * cos + torch.cat([-x2, x1], dim=-1) * sin


class SwiGLU(nn.Module):
    def __init__(self, dim, hidden):
        super().__init__()
        self.w1 = nn.Linear(dim, hidden, bias=False)
        self.w2 = nn.Linear(hidden, dim, bias=False)
        self.w3 = nn.Linear(dim, hidden, bias=False)
    def forward(self, x):
        return self.w2(F.silu(self.w1(x)) * self.w3(x))


class GQA(nn.Module):
    def __init__(self, dim, n_heads, n_kv_heads, dropout=0.0, max_len=2048, theta=10000.0):
        super().__init__()
        self.n_h = n_heads
        self.n_kv = n_kv_heads
        self.n_rep = n_heads // n_kv_heads
        self.hd = dim // n_heads
        self.q = nn.Linear(dim, n_heads * self.hd, bias=False)
        self.k = nn.Linear(dim, n_kv_heads * self.hd, bias=False)
        self.v = nn.Linear(dim, n_kv_heads * self.hd, bias=False)
        self.out = nn.Linear(dim, dim, bias=False)
        self.rope = RoPE(self.hd, max_len, theta)
        self.drop_p = dropout

    def forward(self, x, past_kv=None, use_cache=False):
        B, T, C = x.shape
        offset = past_kv[0].size(2) if past_kv else 0
        q = self.rope(self.q(x).view(B, T, self.n_h, self.hd).transpose(1, 2), offset)
        k = self.rope(self.k(x).view(B, T, self.n_kv, self.hd).transpose(1, 2), offset)
        v = self.v(x).view(B, T, self.n_kv, self.hd).transpose(1, 2)
        if past_kv:
            k = torch.cat([past_kv[0], k], dim=2)
            v = torch.cat([past_kv[1], v], dim=2)
        new_kv = (k, v) if use_cache else None
        if self.n_rep > 1:
            k = k[:, :, None].expand(B, self.n_kv, self.n_rep, -1, -1).reshape(B, self.n_h, -1, self.hd)
            v = v[:, :, None].expand(B, self.n_kv, self.n_rep, -1, -1).reshape(B, self.n_h, -1, self.hd)
        if past_kv is None:
            out = F.scaled_dot_product_attention(q, k, v, dropout_p=self.drop_p if self.training else 0.0, is_causal=True)
        else:
            if T == 1:
                out = F.scaled_dot_product_attention(q, k, v, dropout_p=self.drop_p if self.training else 0.0)
            else:
                mask = torch.ones(T, k.size(2), dtype=torch.bool, device=x.device).tril(diagonal=k.size(2) - T)
                out = F.scaled_dot_product_attention(q, k, v, attn_mask=mask, dropout_p=self.drop_p if self.training else 0.0)
        return self.out(out.transpose(1, 2).reshape(B, T, C)), new_kv


class Block(nn.Module):
    def __init__(self, dim, n_h, n_kv, ff_mult, dropout, max_len, theta):
        super().__init__()
        self.n1 = RMSNorm(dim); self.n2 = RMSNorm(dim)
        self.attn = GQA(dim, n_h, n_kv, dropout, max_len, theta)
        self.ffn = SwiGLU(dim, int(dim * ff_mult))
    def forward(self, x, past_kv=None, use_cache=False):
        a, kv = self.attn(self.n1(x), past_kv, use_cache)
        return x + a + self.ffn(self.n2(x + a)), kv


class MicroMusic(nn.Module):
    def __init__(self, vocab_size, dim, n_layers, n_heads, n_kv_heads, ff_mult,
                 dropout, max_len, theta, grad_ckpt=False):
        super().__init__()
        self.vocab_size = vocab_size
        self.max_len = max_len
        self.grad_ckpt = grad_ckpt
        self.emb = nn.Embedding(vocab_size, dim)
        self.drop = nn.Dropout(dropout)
        self.blocks = nn.ModuleList([
            Block(dim, n_heads, n_kv_heads, ff_mult, dropout, max_len, theta)
            for _ in range(n_layers)
        ])
        self.norm = RMSNorm(dim)
        self.lm_head = nn.Linear(dim, vocab_size, bias=False)
        self.lm_head.weight = self.emb.weight
        std = 0.02
        for name, m in self.named_modules():
            if isinstance(m, nn.Linear):
                nn.init.normal_(m.weight, 0, std)
                if name.startswith("blocks") and ("attn.out" in name or "ffn.w2" in name):
                    nn.init.normal_(m.weight, 0, std / math.sqrt(2 * n_layers))
            elif isinstance(m, nn.Embedding):
                nn.init.normal_(m.weight, 0, std)

    def forward(self, idx, targets=None, past_kv=None, use_cache=False,
                loss_weights=None, label_smoothing: float = 0.0):
        x = self.drop(self.emb(idx))
        new_kvs = [] if use_cache else None
        for i, block in enumerate(self.blocks):
            kv_i = past_kv[i] if past_kv else None
            if self.grad_ckpt and self.training and not use_cache:
                x, kv = torch.utils.checkpoint.checkpoint(block, x, kv_i, use_cache, use_reentrant=False)
            else:
                x, kv = block(x, kv_i, use_cache)
            if use_cache: new_kvs.append(kv)
        logits = self.lm_head(self.norm(x))
        loss = None
        if targets is not None:
            logits_flat = logits.view(-1, logits.size(-1))
            targets_flat = targets.view(-1)
            if label_smoothing > 0.0:
                n_classes = logits_flat.size(-1)
                log_probs = F.log_softmax(logits_flat, dim=-1)
                with torch.no_grad():
                    true_dist = torch.zeros_like(log_probs)
                    valid = targets_flat != -100
                    true_dist[valid] = label_smoothing / (n_classes - 1)
                    true_dist[valid].scatter_(1, targets_flat[valid].unsqueeze(1),
                                              1.0 - label_smoothing)
                ce = -(log_probs * true_dist).sum(-1)
                ce = torch.where(targets_flat == -100, torch.zeros_like(ce), ce)
            else:
                ce = F.cross_entropy(logits_flat, targets_flat,
                                     reduction='none', ignore_index=-100)
            if loss_weights is not None:
                lw = loss_weights.view(-1)
                lw = torch.where(targets_flat == -100, torch.zeros_like(lw), lw)
                loss = (ce * lw).sum() / (lw.sum() + 1e-8)
            else:
                valid = (targets_flat != -100).float()
                loss = (ce * valid).sum() / (valid.sum() + 1e-8)
        return logits, loss, new_kvs

    @torch.no_grad()
    def generate(self, idx, max_new_tokens, temperature=1.0, top_p=0.95, top_k=50,
                 rep_penalty=1.05, banned_tokens=None, stop_tokens=None,
                 logits_processor=None, past_kv=None, use_kv_cache=True):
        self.eval()
        device = idx.device
        generated = []
        recent = deque(maxlen=32)

        # Pre-allocate output buffer để tránh torch.cat mỗi bước
        init_len = idx.size(1)
        idx_buf = torch.empty((idx.size(0), init_len + max_new_tokens),
                              dtype=torch.long, device=device)
        idx_buf[:, :init_len] = idx
        cur_len = init_len

        for step in range(max_new_tokens):
            if use_kv_cache and past_kv is not None:
                inp = idx_buf[:, cur_len - 1:cur_len]
            else:
                inp = idx_buf[:, max(0, cur_len - self.max_len):cur_len]

            logits, _, new_kvs = self(
                inp, past_kv=past_kv if use_kv_cache else None, use_cache=use_kv_cache
            )
            if use_kv_cache:
                past_kv = new_kvs

            logits = logits[:, -1, :].float() / max(temperature, 1e-5)

            if banned_tokens:
                for b_tok in banned_tokens:
                    if 0 <= b_tok < logits.size(-1):
                        logits[:, b_tok] = -float("inf")

            if rep_penalty != 1.0 and recent:
                recent_unique = list(set(recent))
                recent_t = torch.tensor(recent_unique, dtype=torch.long, device=device)
                valid_mask = (recent_t >= 0) & (recent_t < logits.size(-1))
                recent_t = recent_t[valid_mask]
                if recent_t.numel() > 0:
                    vals = logits[:, recent_t]
                    logits[:, recent_t] = torch.where(
                        vals > 0, vals / rep_penalty, vals * rep_penalty
                    )

            if logits_processor:
                for proc in logits_processor:
                    logits = proc(inp, logits)

            if top_k > 0:
                v, _ = torch.topk(logits, min(top_k, logits.size(-1)))
                logits[logits < v[:, [-1]]] = -float("inf")
            if 0 < top_p < 1:
                sl, si = torch.sort(logits, descending=True)
                probs = F.softmax(sl, -1)
                cp = torch.cumsum(probs, -1)
                sl[(cp - probs) >= top_p] = -float("inf")
                logits = sl.scatter(1, si, sl)

            if torch.isinf(logits).all() or torch.isnan(logits).any():
                logits = torch.ones_like(logits)

            probs = F.softmax(logits, -1)
            tok = torch.multinomial(probs, 1)

            idx_buf[:, cur_len] = tok.squeeze(-1)
            cur_len += 1
            tok_id = tok[0, 0].item()
            generated.append(tok_id)
            recent.append(tok_id)
            if stop_tokens and tok_id in stop_tokens and step >= max_new_tokens * 0.8:
                break
        return generated, past_kv


# ============================================================================
# DATASET
# ============================================================================
class TokenBinDataset(Dataset):
    def __init__(self, bin_path: str, seq_len: int, vocab_size: int, load_to_ram: bool = False):
        self.seq_len = seq_len; self.vocab_size = vocab_size; self.loaded_to_ram = False
        with open(bin_path, "rb") as f:
            self.num_samples, _ = struct.unpack("<QQ", f.read(16))
        if load_to_ram:
            try:
                with open(bin_path, "rb") as f:
                    f.seek(16); arr = np.frombuffer(f.read(), dtype=np.uint32)
                self.data = arr.reshape(self.num_samples, seq_len + 1).copy()
                self.loaded_to_ram = True
            except Exception:
                self.data = np.memmap(bin_path, dtype=np.uint32, mode="r",
                                      offset=16, shape=(self.num_samples, seq_len + 1))
        else:
            self.data = np.memmap(bin_path, dtype=np.uint32, mode="r",
                                  offset=16, shape=(self.num_samples, seq_len + 1))
    def __len__(self): return self.num_samples
    def __getitem__(self, idx):
        row = self.data[idx].astype(np.int64)
        x, y = row[:-1], row[1:]
        x = np.clip(x, 0, self.vocab_size - 1)
        y[y == PAD_ID] = -100
        y = np.clip(y, -100, self.vocab_size - 1)
        return torch.from_numpy(x), torch.from_numpy(y)


class ReplayDataset(Dataset):
    def __init__(self, new_ds, replay_ds, replay_ratio=0.25, seed=42):
        self.new_ds = new_ds; self.replay_ds = replay_ds; self.replay_ratio = replay_ratio
        self.len_new = len(new_ds); self.len_replay = len(replay_ds) if replay_ds else 0
        self.seed = seed
        self._rng = random.Random(seed)
    def __len__(self): return self.len_new
    def __getitem__(self, idx):
        if self.replay_ds is not None and self.len_replay > 0 and self._rng.random() < self.replay_ratio:
            return self.replay_ds[self._rng.randint(0, self.len_replay - 1)]
        return self.new_ds[idx]


# ============================================================================
# AUTO-GZIP / AUTO-SLIM / CHECKPOINT MANAGER
# ============================================================================
def gzip_file_compact(file_path: Path, keep_original: bool = False,
                      compresslevel: int = 6, label: str = "") -> bool:
    try:
        if not file_path.exists() or file_path.suffix == ".gz":
            return False
        gz_path = file_path.with_suffix(file_path.suffix + ".gz")
        if gz_path.exists():
            try: gz_path.unlink()
            except Exception: pass
        sz_before = file_path.stat().st_size
        with open(file_path, "rb") as fin, gzip.open(gz_path, "wb", compresslevel=compresslevel) as fout:
            shutil.copyfileobj(fin, fout)
        sz_after = gz_path.stat().st_size
        if not keep_original:
            try: file_path.unlink()
            except Exception: pass
        tag = f"[{label}] " if label else ""
        print(f"🗜️ {tag}Nén: {file_path.name} ({sz_before/1e6:.2f}MB) → "
              f"{gz_path.name} ({sz_after/1e6:.2f}MB) | tiết kiệm {100*(1-sz_after/max(sz_before,1)):.1f}%")
        return True
    except Exception as e:
        print(f"⚠️ Nén lỗi {file_path.name}: {e}")
        return False


def auto_compress_all_checkpoints(ckpt_dir: Path, stem: str,
                                  keep_last_pt: bool = True, label: str = "auto-gz"):
    try:
        if not ckpt_dir.exists(): return
        candidates = []
        for f in ckpt_dir.glob("*.pt"):
            if keep_last_pt and f.name == f"{stem}_last.pt":
                continue
            if f.suffix == ".tmp": continue
            candidates.append(f)
        n_ok = sum(1 for f in candidates if gzip_file_compact(f, keep_original=False,
                                                              compresslevel=6, label=label))
        if n_ok > 0:
            print(f"🗜️ {label}: đã nén {n_ok} file .pt")
    except Exception as e:
        print(f"⚠️ auto_compress_all lỗi: {e}")


class CheckpointManager:
    def __init__(self, ckpt_dir: Path, keep_last_n: int = 2,
                 auto_gz: bool = True, gz_keep_last_pt: bool = True):
        self.ckpt_dir = ckpt_dir
        self.keep_last_n = keep_last_n
        self.auto_gz = auto_gz
        self.gz_keep_last_pt = gz_keep_last_pt
        self.ckpt_dir.mkdir(parents=True, exist_ok=True)

    def _make_state(self, model, opt, step, best_loss, args, vocab_size,
                    val_loss=None, ema_sd=None, best_val=None,
                    use_ema_for_eval=False):
        state = {
            "model": model.state_dict(),
            "optimizer": opt.state_dict() if opt is not None else None,
            "step": step, "best_loss": best_loss, "vocab_size": vocab_size,
            "seq_len": args.seq_len, "dim": args.dim, "layers": args.layers,
            "n_heads": args.n_heads, "n_kv_heads": args.n_kv_heads,
            "ff_mult": args.ff_mult, "args": vars(args),
        }
        if val_loss is not None: state["val_loss"] = val_loss
        if best_val is not None: state["best_val_loss"] = best_val
        if ema_sd is not None: state["ema"] = ema_sd
        state["use_ema_for_eval"] = bool(use_ema_for_eval)
        return state

    def save(self, model, opt, step, best_loss, args, vocab_size,
             is_best=False, val_loss=None, ema_sd=None, step_ckpt=False,
             best_val=None, use_ema_for_eval=False):
        state = self._make_state(model, opt, step, best_loss, args, vocab_size,
                                 val_loss=val_loss, ema_sd=ema_sd,
                                 best_val=best_val, use_ema_for_eval=use_ema_for_eval)

        last_path = self.ckpt_dir / f"{args.ckpt_stem}_last.pt"
        tmp = str(last_path) + ".tmp"
        torch.save(state, tmp); os.replace(tmp, str(last_path))

        if is_best:
            best_path = self.ckpt_dir / f"{args.ckpt_stem}_best.pt"
            tmp_best = str(best_path) + ".tmp"
            torch.save(state, tmp_best); os.replace(tmp_best, str(best_path))
            print(f"🌟 Best Model (BestVal={best_val if best_val is not None else 'n/a'} "
                  f"| TrainLoss={best_loss:.4f}"
                  + (f" | Val={val_loss:.4f}" if val_loss is not None else "")
                  + f" | EMA={'on' if use_ema_for_eval else 'off'}) → {best_path.name}")

        if step_ckpt:
            step_path = self.ckpt_dir / f"{args.ckpt_stem}_step_{step:06d}.pt"
            tmp_step = str(step_path) + ".tmp"
            torch.save(state, tmp_step); os.replace(tmp_step, str(step_path))
            print(f"💾 Step checkpoint → {step_path.name}")
            self._cleanup_old_steps(args.ckpt_stem)
            if self.auto_gz:
                self._compress_step_checkpoints(args.ckpt_stem, exclude=step_path)

        if ema_sd is not None:
            ema_path = self.ckpt_dir / f"{args.ckpt_stem}_ema.pt"
            tmp_ema = str(ema_path) + ".tmp"
            ema_state = {k: v for k, v in state.items() if k != "model"}
            ema_state["model"] = ema_sd
            torch.save(ema_state, tmp_ema); os.replace(tmp_ema, str(ema_path))

        if self.auto_gz:
            self._compress_all(keep_last_pt=True, label="auto-gz")

    def _cleanup_old_steps(self, stem: str):
        step_files = sorted(self.ckpt_dir.glob(f"{stem}_step_*.pt"))
        step_gzs = sorted(self.ckpt_dir.glob(f"{stem}_step_*.pt.gz"))
        all_steps = sorted(step_files + step_gzs, key=lambda p: p.name)
        if len(all_steps) > self.keep_last_n:
            for f in all_steps[:-self.keep_last_n]:
                try:
                    f.unlink(); print(f"🗑️ Đã xoá checkpoint cũ: {f.name}")
                except Exception: pass

    def _compress_step_checkpoints(self, stem: str, exclude: Optional[Path] = None):
        try:
            for f in sorted(self.ckpt_dir.glob(f"{stem}_step_*.pt")):
                if exclude is not None and f == exclude: continue
                gzip_file_compact(f, keep_original=False, compresslevel=6, label="step-gz")
        except Exception as e:
            print(f"⚠️ _compress_step lỗi: {e}")

    def _compress_all(self, keep_last_pt: bool = True, label: str = "auto-gz"):
        try:
            for f in sorted(self.ckpt_dir.glob("*.pt")):
                if keep_last_pt and f.name.endswith("_last.pt"): continue
                if keep_last_pt and f.name.endswith("_emergency.pt"): continue
                gzip_file_compact(f, keep_original=False, compresslevel=6, label=label)
        except Exception as e:
            print(f"⚠️ _compress_all lỗi: {e}")


def auto_slim(ckpt_path: Path, out_path: Optional[Path] = None):
    try:
        if not ckpt_path.exists(): return
        ck = torch.load(ckpt_path, map_location="cpu", weights_only=False)
        model_sd = {k: (v.half() if v.is_floating_point() else v)
                    for k, v in ck["model"].items()}
        slim = {
            "model": model_sd, "vocab_size": ck.get("vocab_size"),
            "seq_len": ck.get("seq_len"), "dim": ck.get("dim"),
            "layers": ck.get("layers"), "n_heads": ck.get("n_heads"),
            "n_kv_heads": ck.get("n_kv_heads"), "ff_mult": ck.get("ff_mult"),
            "step": ck.get("step"), "best_loss": ck.get("best_loss"),
            "best_val_loss": ck.get("best_val_loss"),
            "val_loss": ck.get("val_loss"),
            "use_ema_for_eval": ck.get("use_ema_for_eval", False),
            "args": ck.get("args"),
        }
        if "ema" in ck:
            slim["ema"] = {k: (v.half() if v.is_floating_point() else v)
                           for k, v in ck["ema"].items()}
        if out_path is None:
            out_path = ckpt_path.with_name(ckpt_path.stem + "_slim.pt")
        tmp = str(out_path) + ".tmp"
        torch.save(slim, tmp); os.replace(tmp, str(out_path))
        print(f"✅ Auto-slim: {out_path.name} ({out_path.stat().st_size/1e6:.1f} MB)")
        gzip_file_compact(out_path, keep_original=False, compresslevel=6, label="slim-gz")
    except KeyboardInterrupt:
        print("⚠️ Auto-slim bị ngắt do Ctrl+C.")
    except Exception as e:
        print(f"⚠️ Auto-slim lỗi: {e}")


# ============================================================================
# NOVELTY / CONTOUR
# ============================================================================
class NoveltyTracker:
    def __init__(self, history_path: Optional[Path] = None, max_size: int = 64):
        self.max_size = max_size
        self.fingerprints = deque(maxlen=max_size)
        self.contours = deque(maxlen=max_size)
        if history_path and history_path.exists():
            self._load_history(history_path)
    def _load_history(self, path: Path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                for line in f:
                    if not line.strip(): continue
                    try:
                        rec = json.loads(line)
                        fp = rec.get("motif_fingerprint")
                        if fp: self.fingerprints.append(fp)
                        contour = rec.get("pitch_contour")
                        if contour: self.contours.append(tuple(contour))
                    except Exception: continue
        except Exception: pass
    @staticmethod
    def compute_fingerprint(notes):
        if not notes: return ""
        seq = []
        for i, (s, d, p, v) in enumerate(notes[:8]):
            seq.append(f"{p}" if i == 0 else f"{p - notes[i-1][2]:+d}")
            seq.append(f"{round(d, 2)}")
        raw = "|".join(seq)
        import hashlib
        return hashlib.md5(raw.encode()).hexdigest()[:12]
    @staticmethod
    def compute_contour(notes):
        if len(notes) < 2: return ()
        return tuple(1 if notes[i][2] > notes[i-1][2] else (-1 if notes[i][2] < notes[i-1][2] else 0)
                     for i in range(1, min(16, len(notes))))
    def is_too_similar(self, notes, threshold=0.85):
        if not self.contours or not notes: return False, 0.0
        new_contour = self.compute_contour(notes)
        if not new_contour: return False, 0.0
        best_sim = 0.0
        for old in self.contours:
            if not old: continue
            m = min(len(new_contour), len(old))
            if m == 0: continue
            matches = sum(1 for i in range(m) if new_contour[i] == old[i])
            sim = matches / m
            if sim > best_sim: best_sim = sim
        return best_sim >= threshold, best_sim
    def record(self, notes):
        fp = self.compute_fingerprint(notes)
        if fp: self.fingerprints.append(fp)
        contour = self.compute_contour(notes)
        if contour: self.contours.append(contour)
    def suggest_motif_transform(self, notes):
        if not notes: return "original"
        seed = hash(self.compute_fingerprint(notes)) % 6
        return ["transpose_up", "invert", "retrograde", "transpose_down", "augment", "sequence"][seed]


class PitchContourSimilarity:
    @staticmethod
    def compute(notes, window=16):
        if len(notes) < 2: return []
        notes = sorted(notes, key=lambda n: n[0])
        contour = []
        for i in range(1, min(window, len(notes))):
            diff = notes[i][2] - notes[i-1][2]
            contour.append(1 if diff > 0 else (-1 if diff < 0 else 0))
        return contour
    @staticmethod
    def similarity(contour_a, contour_b):
        if not contour_a or not contour_b: return 0.0
        m = min(len(contour_a), len(contour_b))
        if m == 0: return 0.0
        return sum(1 for i in range(m) if contour_a[i] == contour_b[i]) / m
    @staticmethod
    def section_diversity(section_contours):
        names = list(section_contours.keys())
        if len(names) < 2: return {}
        result = {}
        for i in range(len(names)):
            for j in range(i+1, len(names)):
                result[f"{names[i]}_vs_{names[j]}"] = round(
                    PitchContourSimilarity.similarity(section_contours[names[i]],
                                                      section_contours[names[j]]), 3)
        return result


# ============================================================================
# SIGNAL HANDLER (thread-safe)
# ============================================================================
class SignalState:
    def __init__(self):
        self.interrupted = False
        self._lock = threading.Lock()
        self._handled = False

    def reset(self):
        with self._lock:
            self.interrupted = False
            self._handled = False

    def set(self) -> bool:
        with self._lock:
            if self._handled:
                return False
            self._handled = True
            self.interrupted = True
            return True

    def trigger_stop(self):
        with self._lock:
            self.interrupted = True


SIG = SignalState()


class TrainingInterrupted(Exception):
    pass


def signal_handler(sig, frame):
    if not SIG.set():
        print("\n⚠️ Đã nhận lệnh dừng rồi! Đang hoàn tất lưu — đừng nhấn Ctrl+C nữa...")
        return
    print("\n⚠️ DỪNG! Đang lưu checkpoint an toàn (đợi 5–10 giây, đừng nhấn Ctrl+C nữa)...")
    raise TrainingInterrupted()


signal.signal(signal.SIGINT, signal_handler)


# ============================================================================
# v7.0 LR SCHEDULER
# ============================================================================
class AdaptiveLRScheduler:
    def __init__(self, optimizer, total_steps: int, warmup_steps: int,
                 min_lr_ratio: float = 0.05, plateau_patience: int = 3,
                 plateau_factor: float = 0.7):
        self.opt = optimizer
        self.total_steps = total_steps
        self.warmup_steps = warmup_steps
        self.min_lr_ratio = min_lr_ratio
        self.plateau_patience = plateau_patience
        self.plateau_factor = plateau_factor
        self.base_lrs = [g["lr"] for g in optimizer.param_groups]
        self.plateau_mult = 1.0
        self.bad_evals = 0
        self.best_val = float("inf")
        self._last_step = 0

    def _cosine_ratio(self, step: int) -> float:
        if step < self.warmup_steps:
            return step / max(1, self.warmup_steps)
        prog = (step - self.warmup_steps) / max(1, self.total_steps - self.warmup_steps)
        prog = min(max(prog, 0.0), 1.0)
        cos = 0.5 * (1.0 + math.cos(math.pi * prog))
        return self.min_lr_ratio + (1.0 - self.min_lr_ratio) * cos

    def step(self, step: int):
        ratio = self._cosine_ratio(step) * self.plateau_mult
        ratio = max(ratio, 1e-6)
        for g, base in zip(self.opt.param_groups, self.base_lrs):
            g["lr"] = base * ratio
        self._last_step = step

    def on_val(self, val_loss: float):
        if val_loss < self.best_val - 0.002:
            self.best_val = val_loss
            self.bad_evals = 0
        else:
            self.bad_evals += 1
            if self.bad_evals >= self.plateau_patience:
                self.plateau_mult *= self.plateau_factor
                self.plateau_mult = max(self.plateau_mult, 0.05)
                self.bad_evals = 0
                print(f"📉 LR plateau reduce → x{self.plateau_mult:.2f} (bad_evals reset)")

    def get_last_lr(self):
        return [g["lr"] for g in self.opt.param_groups]


# ============================================================================
# TRAIN (v7.1)
# ============================================================================
def do_train(args):
    SIG.reset()

    device = "cuda" if torch.cuda.is_available() else "cpu"
    if device == "cuda":
        torch.backends.cuda.matmul.allow_tf32 = True
        torch.backends.cudnn.allow_tf32 = True
        try: torch.backends.cuda.matmul.allow_fp16_reduced_precision_reduction = True
        except Exception: pass

    meta_file = Path(args.data) / "meta.json"
    if meta_file.exists():
        meta = json.loads(meta_file.read_text())
        args.vocab_size = meta.get("vocab_size", args.vocab_size)
        if args.seq_len == 1024: args.seq_len = meta.get("seq_len", args.seq_len)

    ckpt_path = Path(args.ckpt); ckpt_dir = ckpt_path.parent; args.ckpt_stem = ckpt_path.stem
    ckpt_mgr = CheckpointManager(
        ckpt_dir,
        keep_last_n=args.keep_checkpoints,
        auto_gz=args.auto_gz,
        gz_keep_last_pt=True,
    )

    drive_backup = Path("/content/drive/MyDrive/music_ckpt")
    drive_backup_ok = drive_backup.exists()
    if drive_backup_ok:
        try:
            drive_backup.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        print(f"☁️ Backup Drive bật: {drive_backup}")
    else:
        # thử tạo nếu /content/drive/MyDrive tồn tại
        drive_root = Path("/content/drive/MyDrive")
        if drive_root.exists():
            try:
                drive_backup.mkdir(parents=True, exist_ok=True)
                drive_backup_ok = True
                print(f"☁️ Backup Drive bật (auto tạo): {drive_backup}")
            except Exception as e:
                print(f"⚠️ Không tạo được thư mục backup Drive: {e}")
        if not drive_backup_ok:
            print("ℹ️ Không thấy Google Drive — chỉ lưu local.")

    start_step = 0
    best_loss = float("inf")
    best_val = float("inf")
    old_weights = None
    resume_from_ckpt = (not args.fresh) and ckpt_path.exists()
    ema_sd = None

    if resume_from_ckpt:
        print(f"🔄 Continual Learning: khôi phục từ {ckpt_path}")
        ck_prev = torch.load(ckpt_path, map_location="cpu", weights_only=False)
        prev_dim = ck_prev.get("dim", args.dim); prev_layers = ck_prev.get("layers", args.layers)
        prev_n_heads = ck_prev.get("n_heads", 8); prev_n_kv = ck_prev.get("n_kv_heads", prev_n_heads)
        prev_ff_mult = ck_prev.get("ff_mult", 4.0); prev_vocab = ck_prev.get("vocab_size", args.vocab_size)
        if prev_dim != args.dim or prev_layers != args.layers:
            print(f"⚠️ Kiến trúc khác (dim={prev_dim}, layers={prev_layers}) → dùng ckpt")
            args.dim, args.layers = prev_dim, prev_layers
        if prev_n_heads != args.n_heads:
            print(f"⚠️ n_heads khác (ckpt={prev_n_heads}) → dùng ckpt")
            args.n_heads, args.n_kv_heads = prev_n_heads, prev_n_kv
        if prev_ff_mult != args.ff_mult:
            print(f"⚠️ ff_mult khác (ckpt={prev_ff_mult}) → dùng ckpt"); args.ff_mult = prev_ff_mult
        if prev_vocab != args.vocab_size:
            print(f"⚠️ vocab khác (ckpt={prev_vocab}) → dùng ckpt"); args.vocab_size = prev_vocab
        start_step = ck_prev.get("step", 0)
        best_loss = ck_prev.get("best_loss", float("inf"))
        best_val = ck_prev.get("best_val_loss", ck_prev.get("val_loss", float("inf")))
        if not math.isfinite(best_val):
            best_val = float("inf")

        # v7.1: reset best theo cờ
        has_opt_ck = "optimizer" in ck_prev and ck_prev["optimizer"] is not None
        if args.reset_best:
            print("🔄 --reset-best: đặt lại best_loss=inf và best_val=inf")
            best_loss = float("inf")
            best_val = float("inf")
        elif args.reset_best_val:
            print("🔄 --reset-best-val: đặt lại best_val=inf (giữ best_loss)")
            best_val = float("inf")
        elif args.auto_reset_best_on_slim and not has_opt_ck:
            print("🔄 Tự động reset best_val=inf (resume từ slim, không có optimizer)")
            best_val = float("inf")

        if "ema" in ck_prev and ck_prev["ema"]:
            ema_sd = {k: v.cpu().to(torch.float32) if v.is_floating_point() else v.cpu()
                      for k, v in ck_prev["ema"].items()}
        model = MicroMusic(vocab_size=args.vocab_size, dim=args.dim, n_layers=args.layers,
                           n_heads=args.n_heads, n_kv_heads=args.n_kv_heads,
                           ff_mult=args.ff_mult, dropout=0.0, max_len=args.seq_len,
                           theta=10000.0, grad_ckpt=args.grad_ckpt).to(device)
        sd = {k[10:] if k.startswith("_orig_mod.") else k: v for k, v in ck_prev["model"].items()}
        sd = {k: (v.float() if v.is_floating_point() else v) for k, v in sd.items()}
        model.load_state_dict(sd, strict=False)
        old_weights = {k: v.detach().clone().to(device) for k, v in sd.items() if v.is_floating_point()}
        print(f"✅ Khôi phục: step={start_step}, best_loss={best_loss:.4f}, best_val={best_val:.4f}")
    else:
        model = MicroMusic(vocab_size=args.vocab_size, dim=args.dim, n_layers=args.layers,
                           n_heads=args.n_heads, n_kv_heads=args.n_kv_heads,
                           ff_mult=args.ff_mult, dropout=0.0, max_len=args.seq_len,
                           theta=10000.0, grad_ckpt=args.grad_ckpt).to(device)

    decay_params, no_decay_params = [], []
    for n, p in model.named_parameters():
        if not p.requires_grad: continue
        if p.ndim < 2 or "norm" in n or "bias" in n or "emb" in n or "scale" in n:
            no_decay_params.append(p)
        else: decay_params.append(p)
    param_groups = [
        {"params": decay_params, "weight_decay": args.weight_decay},
        {"params": no_decay_params, "weight_decay": 0.0},
    ]
    if HAS_BNB and device == "cuda":
        opt = bnb.optim.AdamW8bit(param_groups, lr=args.lr)
    elif device == "cuda":
        try:
            opt = torch.optim.AdamW(param_groups, lr=args.lr, fused=True)
            print("⚡ Đã bật Fused AdamW (CUDA)")
        except Exception:
            opt = torch.optim.AdamW(param_groups, lr=args.lr)
    else:
        opt = torch.optim.AdamW(param_groups, lr=args.lr)
    if resume_from_ckpt and "optimizer" in ck_prev:
        try: opt.load_state_dict(ck_prev["optimizer"])
        except Exception as e: print(f"⚠️ Không load được optimizer: {e}")

    scheduler = AdaptiveLRScheduler(
        opt, total_steps=args.steps, warmup_steps=args.warmup_steps,
        min_lr_ratio=args.min_lr_ratio,
        plateau_patience=args.plateau_patience,
        plateau_factor=args.plateau_factor,
    )
    scheduler.plateau_mult = 1.0
    scheduler.best_val = best_val if math.isfinite(best_val) else float("inf")
    scheduler.step(start_step)

    scaler = torch.amp.GradScaler("cuda") if device == "cuda" else None

    bin_path = Path(args.data) / "train.bin"
    if not bin_path.exists():
        print("🛠 Đang build train.bin...")
        jsonl_to_bin(str(Path(args.data) / "tokens.jsonl"), str(bin_path), args.seq_len, args.vocab_size)
    load_ram = bin_path.stat().st_size < 250_000_000
    new_ds = TokenBinDataset(str(bin_path), args.seq_len, args.vocab_size, load_to_ram=load_ram)
    if new_ds.loaded_to_ram:
        print(f"📥 Đã load train.bin vào RAM ({bin_path.stat().st_size/1e6:.1f} MB)")

    replay_ds = None
    if args.replay:
        replay_bin = Path(args.replay)
        if replay_bin.exists():
            replay_ds = TokenBinDataset(str(replay_bin), args.seq_len, args.vocab_size,
                                        load_to_ram=replay_bin.stat().st_size < 250_000_000)
            print(f"🔁 Replay buffer: {len(replay_ds)} mẫu ({args.replay_ratio*100:.0f}%)")
    dataset = ReplayDataset(new_ds, replay_ds, replay_ratio=args.replay_ratio)

    val_loader = None
    if args.val_ratio > 0:
        val_size = max(50, int(len(dataset) * args.val_ratio)); train_size = len(dataset) - val_size
        train_ds, val_ds = torch.utils.data.random_split(dataset, [train_size, val_size])
        loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True, drop_last=True,
                            num_workers=args.num_workers, pin_memory=(device == "cuda"),
                            persistent_workers=(args.num_workers > 0),
                            prefetch_factor=2 if args.num_workers > 0 else None)
        val_loader = DataLoader(val_ds, batch_size=args.batch_size, shuffle=False,
                                num_workers=0, pin_memory=(device == "cuda"))
        print(f"📊 Train: {train_size} | Val: {val_size}")
    else:
        loader = DataLoader(dataset, batch_size=args.batch_size, shuffle=True, drop_last=True,
                            num_workers=args.num_workers, pin_memory=(device == "cuda"),
                            persistent_workers=(args.num_workers > 0),
                            prefetch_factor=2 if args.num_workers > 0 else None)

    loss_weights_tensor = torch.ones(args.vocab_size, dtype=torch.float32, device=device)
    loss_weights_tensor[PAD_ID] = 0.0
    loss_weights_tensor[SPECIAL_TOKENS["<|unk|>"]] = 0.0
    if HAS_MIDITOK:
        tok_ref = REMI(TokenizerConfig())
        for k, v in getattr(tok_ref, "vocab", {}).items():
            if not isinstance(k, str) or v >= args.vocab_size: continue
            if "Pitch" in k: loss_weights_tensor[v] = 3.0
            elif "Note_Off" in k or "NoteOn" in k: loss_weights_tensor[v] = 2.5
            elif "Position" in k or "Time" in k: loss_weights_tensor[v] = 2.0
            elif "Velocity" in k: loss_weights_tensor[v] = 1.0
            elif "Duration" in k: loss_weights_tensor[v] = 1.2
    for tid in CONDITIONING_IDS:
        if tid < args.vocab_size: loss_weights_tensor[tid] = 0.3

    ema_model = None
    if args.ema_decay > 0:
        ema_model = copy.deepcopy(model)
        for p in ema_model.parameters(): p.requires_grad_(False)
        if ema_sd is not None:
            try:
                ema_model.load_state_dict(ema_sd, strict=False)
                print("📉 EMA: khôi phục từ checkpoint")
            except Exception as e:
                print(f"⚠️ Không load được EMA cũ: {e}")
        print(f"📉 EMA: decay={args.ema_decay}")

    model_for_train = model
    if args.compile and hasattr(torch, "compile"):
        try:
            model_for_train = torch.compile(model); print("⚡ torch.compile đã bật")
        except Exception as e:
            print(f"⚠️ torch.compile lỗi: {e}")

    print(f"🎯 Vocab={args.vocab_size} | SeqLen={args.seq_len} | Dim={args.dim} | "
          f"Layers={args.layers} | Heads={args.n_heads} | FF={args.ff_mult}")
    print(f"🚀 Train | {len(dataset)} samples | Target: {args.steps} steps")
    print(f"💾 save_every={args.save_every} | keep={args.keep_checkpoints} | auto_gz={args.auto_gz}")
    print(f"🧪 label_smoothing={args.label_smoothing} | lr_sched=adaptive "
          f"(min_ratio={args.min_lr_ratio}, plateau_p={args.plateau_patience}, "
          f"factor={args.plateau_factor})")
    print(f"🔁 reset_best={args.reset_best} | reset_best_val={args.reset_best_val} | "
          f"auto_reset_best_on_slim={args.auto_reset_best_on_slim}")

    model.train()
    step = start_step
    t0 = time.time()
    accum_count = 0
    last_val = None
    bad_val_evals = 0
    use_ema_for_eval = False
    ema_loss_ema = None
    loss_hist = deque(maxlen=200)

    opt.zero_grad(set_to_none=True)

    try:
        while step < args.steps and not SIG.interrupted:
            for bx, by in loader:
                if step >= args.steps or SIG.interrupted: break
                bx = bx.to(device, non_blocking=True); by = by.to(device, non_blocking=True)
                bw = loss_weights_tensor[by.clamp(min=0)]; bw[by == -100] = 0.0

                if scaler:
                    with torch.amp.autocast("cuda"):
                        _, loss, _ = model_for_train(
                            bx, by, loss_weights=bw,
                            label_smoothing=args.label_smoothing)
                else:
                    _, loss, _ = model_for_train(
                        bx, by, loss_weights=bw,
                        label_smoothing=args.label_smoothing)

                loss_val_raw = loss.item()
                if not math.isfinite(loss_val_raw):
                    print(f"⚠️ Loss không hữu hạn ({loss_val_raw}) → skip step")
                    opt.zero_grad(set_to_none=True); accum_count = 0
                    continue
                if ema_loss_ema is not None and loss_val_raw > 8.0 * ema_loss_ema and ema_loss_ema > 1e-3:
                    print(f"⚠️ Loss spike ({loss_val_raw:.3f} >> ema {ema_loss_ema:.3f}) → skip step")
                    opt.zero_grad(set_to_none=True); accum_count = 0
                    continue

                if old_weights is not None and args.anchor_lambda > 0:
                    anchor_loss = 0.0; count = 0
                    for n, p in model.named_parameters():
                        if n in old_weights and p.requires_grad:
                            anchor_loss = anchor_loss + (p - old_weights[n]).pow(2).sum(); count += 1
                    loss = loss + args.anchor_lambda * anchor_loss / max(1, count)

                loss_scaled = loss / args.grad_accum
                if scaler: scaler.scale(loss_scaled).backward()
                else: loss_scaled.backward()
                accum_count += 1

                if accum_count >= args.grad_accum:
                    if scaler:
                        scaler.unscale_(opt)
                        gn = torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                        scaler.step(opt); scaler.update()
                    else:
                        gn = torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                        opt.step()
                    opt.zero_grad(set_to_none=True)
                    accum_count = 0
                    step += 1
                    scheduler.step(step)

                    ema_every = max(1, int(getattr(args, "ema_update_every", 1)))
                    if ema_model is not None and step % ema_every == 0:
                        with torch.no_grad():
                            d = args.ema_decay
                            for ema_p, p in zip(ema_model.parameters(), model.parameters()):
                                ema_p.mul_(d).add_(p, alpha=1 - d)

                    current_loss = loss_val_raw
                    if ema_loss_ema is None:
                        ema_loss_ema = current_loss
                    else:
                        ema_loss_ema = 0.98 * ema_loss_ema + 0.02 * current_loss
                    loss_hist.append(current_loss)

                    if current_loss < best_loss:
                        best_loss = current_loss

                    if step % 100 == 0:
                        ckpt_mgr.save(model, opt, step, best_loss, args, args.vocab_size,
                                      is_best=False, val_loss=last_val, ema_sd=None,
                                      step_ckpt=False, best_val=best_val,
                                      use_ema_for_eval=use_ema_for_eval)

                    if step % args.save_every == 0:
                        ema_sd_cpu = {k: v.cpu() for k, v in ema_model.state_dict().items()} if ema_model else None
                        ckpt_mgr.save(model, opt, step, best_loss, args, args.vocab_size,
                                      is_best=False, val_loss=last_val, ema_sd=ema_sd_cpu,
                                      step_ckpt=True, best_val=best_val,
                                      use_ema_for_eval=use_ema_for_eval)
                        if drive_backup_ok:
                            try:
                                for f in ckpt_dir.glob(f"{args.ckpt_stem}_*.pt*"):
                                    shutil.copy2(f, drive_backup / f.name)
                            except Exception as e:
                                print(f"⚠️ Backup Drive lỗi: {e}")

                    if step % 20 == 0:
                        elapsed = (time.time() - t0) / 60
                        tok_s = step / max(elapsed * 60, 1)
                        print(f"[{step}/{args.steps}] loss={current_loss:.4f} | "
                              f"best_train={best_loss:.4f} | best_val={best_val:.4f} | "
                              f"{elapsed:.1f}min | {tok_s:.2f}step/s | "
                              f"lr={scheduler.get_last_lr()[0]:.2e} | gn={float(gn):.2f}")

                    if val_loader is not None and step % args.val_every == 0:
                        model.eval()
                        val_losses = []
                        with torch.no_grad():
                            for vx, vy in val_loader:
                                vx = vx.to(device, non_blocking=True); vy = vy.to(device, non_blocking=True)
                                bw = loss_weights_tensor[vy.clamp(min=0)]; bw[vy == -100] = 0.0
                                _, vl, _ = model(vx, vy, loss_weights=bw,
                                                 label_smoothing=0.0)
                                val_losses.append(vl.item())
                        last_val = sum(val_losses) / len(val_losses) if val_losses else float("inf")
                        print(f"   📊 Val @ step {step}: {last_val:.4f} (best_val={best_val:.4f})")

                        ema_val = None
                        if ema_model is not None:
                            ema_model.eval()
                            ev = []
                            with torch.no_grad():
                                for vx, vy in val_loader:
                                    vx = vx.to(device, non_blocking=True); vy = vy.to(device, non_blocking=True)
                                    bw = loss_weights_tensor[vy.clamp(min=0)]; bw[vy == -100] = 0.0
                                    _, vl, _ = ema_model(vx, vy, loss_weights=bw, label_smoothing=0.0)
                                    ev.append(vl.item())
                            ema_val = sum(ev) / len(ev) if ev else float("inf")
                            print(f"   📊 EMA Val @ step {step}: {ema_val:.4f}")

                        best_source = "raw"
                        candidate_val = last_val
                        candidate_is_ema = False
                        if ema_val is not None and ema_val < last_val - 1e-4:
                            candidate_val = ema_val
                            candidate_is_ema = True
                            best_source = "ema"

                        if ema_val is not None and ema_val + 0.005 < last_val:
                            if not use_ema_for_eval:
                                print("   🔁 Chuyển eval chính sang EMA (EMA tốt hơn raw)")
                            use_ema_for_eval = True
                        elif ema_val is not None and last_val + 0.005 < ema_val:
                            if use_ema_for_eval:
                                print("   🔁 Chuyển eval chính về raw (raw tốt hơn EMA)")
                            use_ema_for_eval = False

                        scheduler.on_val(candidate_val)

                        if candidate_val < best_val - 1e-4:
                            best_val = candidate_val
                            bad_val_evals = 0
                            ema_sd_cpu = ({k: v.cpu() for k, v in ema_model.state_dict().items()}
                                          if ema_model else None)
                            ckpt_mgr.save(model, opt, step, best_loss, args, args.vocab_size,
                                          is_best=True, val_loss=last_val, ema_sd=ema_sd_cpu,
                                          step_ckpt=False, best_val=best_val,
                                          use_ema_for_eval=candidate_is_ema)
                            print(f"   🏆 NEW BEST VAL ({best_source}): {best_val:.4f}")
                            if drive_backup_ok:
                                try:
                                    best_f = ckpt_dir / f"{args.ckpt_stem}_best.pt"
                                    if best_f.exists():
                                        shutil.copy2(best_f, drive_backup / best_f.name)
                                except Exception as e:
                                    print(f"⚠️ Backup best lỗi: {e}")
                        else:
                            bad_val_evals += 1
                            if args.early_stop_patience > 0 and bad_val_evals >= args.early_stop_patience:
                                print(f"🛑 Early stopping: val không cải thiện {bad_val_evals} lần "
                                      f"(best={best_val:.4f})")
                                SIG.trigger_stop()
                                model.train()
                                break

                        model.train()

                    if args.colab_safe and step % 100 == 0:
                        elapsed_h = (time.time() - t0) / 3600
                        if elapsed_h > 10.5:
                            print(f"⏰ Đã chạy {elapsed_h:.1f}h — lưu gấp!")
                            ema_sd_cpu = ({k: v.cpu() for k, v in ema_model.state_dict().items()}
                                          if ema_model else None)
                            ckpt_mgr.save(model, opt, step, best_loss, args, args.vocab_size,
                                          is_best=False, val_loss=last_val, ema_sd=ema_sd_cpu,
                                          step_ckpt=False, best_val=best_val,
                                          use_ema_for_eval=use_ema_for_eval)
                            SIG.trigger_stop(); break

    except TrainingInterrupted:
        print("\n🛑 TrainingInterrupted — thoát vòng lặp train.")
    except KeyboardInterrupt:
        print("\n🛑 KeyboardInterrupt — thoát vòng lặp train.")
    except Exception as e:
        print(f"\n❌ Lỗi không mong đợi: {e}")
        import traceback; traceback.print_exc()
    finally:
        print("\n💾 Lưu checkpoint cuối...")
        saved_ok = False
        for attempt in range(3):
            try:
                ema_sd_cpu = ({k: v.cpu() for k, v in ema_model.state_dict().items()}
                              if ema_model else None)
                ckpt_mgr.save(model, opt, step, best_loss, args, args.vocab_size,
                              is_best=False, val_loss=last_val, ema_sd=ema_sd_cpu,
                              step_ckpt=False, best_val=best_val,
                              use_ema_for_eval=use_ema_for_eval)
                saved_ok = True
                break
            except KeyboardInterrupt:
                print(f"⚠️ Bị ngắt lần {attempt+1} — thử lại lưu ({attempt+2}/3)...")
            except Exception as e:
                print(f"⚠️ Lỗi lưu lần {attempt+1}: {e}")
                time.sleep(1)

        if not saved_ok:
            print("⚠️ Không lưu được checkpoint cuối qua ckpt_mgr — thử lưu thô...")
            try:
                raw_path = ckpt_dir / f"{args.ckpt_stem}_emergency.pt"
                torch.save({
                    "model": model.state_dict(), "step": step,
                    "best_loss": best_loss, "best_val_loss": best_val,
                    "val_loss": last_val,
                    "vocab_size": args.vocab_size,
                    "seq_len": args.seq_len, "dim": args.dim, "layers": args.layers,
                    "n_heads": args.n_heads, "n_kv_heads": args.n_kv_heads,
                    "ff_mult": args.ff_mult, "args": vars(args),
                    "use_ema_for_eval": use_ema_for_eval,
                }, str(raw_path))
                print(f"✅ Đã lưu emergency: {raw_path.name}")
            except Exception as e:
                print(f"❌ Emergency save cũng lỗi: {e}")

        try:
            last_pt = ckpt_dir / f"{args.ckpt_stem}_last.pt"
            if last_pt.exists():
                auto_slim(last_pt)
        except KeyboardInterrupt:
            print("⚠️ Bỏ qua auto_slim do Ctrl+C.")
        except Exception as e:
            print(f"⚠️ Lỗi auto_slim: {e}")

        try:
            auto_compress_all_checkpoints(ckpt_dir, args.ckpt_stem,
                                          keep_last_pt=True, label="final-gz")
        except KeyboardInterrupt:
            print("⚠️ Bỏ qua final auto-gz do Ctrl+C.")
        except Exception as e:
            print(f"⚠️ final auto-gz lỗi: {e}")

        if drive_backup_ok:
            try:
                for f in ckpt_dir.glob(f"{args.ckpt_stem}_*.pt*"):
                    shutil.copy2(f, drive_backup / f.name)
                print(f"☁️ Đã backup Drive: {drive_backup}")
            except Exception as e:
                print(f"⚠️ Backup Drive cuối lỗi: {e}")

        print("✅ Xong! Yên tâm tắt máy.")
        print(f"📁 Checkpoints tại: {ckpt_dir}")


# ============================================================================
# CLI
# ============================================================================
if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--data", default="./run/prepared")
    p.add_argument("--ckpt", default="./run/music_v6.pt")
    p.add_argument("--replay", default=None)
    p.add_argument("--replay-ratio", type=float, default=0.25)
    p.add_argument("--anchor-lambda", type=float, default=1e-4)
    p.add_argument("--batch-size", type=int, default=16)
    p.add_argument("--grad-accum", type=int, default=2)
    p.add_argument("--lr", type=float, default=6e-4)
    p.add_argument("--min-lr-ratio", type=float, default=0.05)
    p.add_argument("--plateau-patience", type=int, default=3)
    p.add_argument("--plateau-factor", type=float, default=0.7)
    p.add_argument("--warmup-steps", type=int, default=1000)
    p.add_argument("--weight-decay", type=float, default=0.05)
    p.add_argument("--label-smoothing", type=float, default=0.03)
    p.add_argument("--steps", type=int, default=20000)
    p.add_argument("--seq-len", type=int, default=1024)
    p.add_argument("--vocab-size", type=int, default=DEFAULT_VOCAB_SIZE)
    p.add_argument("--dim", type=int, default=768)
    p.add_argument("--layers", type=int, default=10)
    p.add_argument("--n-heads", type=int, default=12)
    p.add_argument("--n-kv-heads", type=int, default=12)
    p.add_argument("--ff-mult", type=float, default=3.5)
    p.add_argument("--num-workers", type=int, default=4)
    p.add_argument("--ema-decay", type=float, default=0.999)
    p.add_argument("--ema-update-every", type=int, default=1,
                   help="Cập nhật EMA mỗi N bước optimizer (mặc định: 1)")
    p.add_argument("--val-ratio", type=float, default=0.05)
    p.add_argument("--val-every", type=int, default=500)
    p.add_argument("--grad-ckpt", action="store_true")
    p.add_argument("--compile", action="store_true")
    p.add_argument("--early-stop-patience", type=int, default=4)
    p.add_argument("--save-every", type=int, default=1000)
    p.add_argument("--keep-checkpoints", type=int, default=2)
    p.add_argument("--auto-gz", action="store_true", default=True)
    p.add_argument("--colab-safe", action="store_true")
    p.add_argument("--fresh", action="store_true")
    # v7.1: reset best
    p.add_argument("--reset-best", action="store_true",
                   help="Reset cả best_loss và best_val về inf khi resume")
    p.add_argument("--reset-best-val", action="store_true",
                   help="Chỉ reset best_val về inf khi resume (giữ best_loss)")
    p.add_argument("--auto-reset-best-on-slim", action="store_true", default=True,
                   help="Tự reset best_val=inf khi resume từ slim (không có optimizer)")
    args = p.parse_args()
    do_train(args)