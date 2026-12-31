"""mobile_runtime.py - Tối ưu cục bộ cho điện thoại Termux/Pydroid (v20.0).

Bao gồm:
  * #2  VirtualStyleLoRA: vector phong cách siêu nhẹ (vài KB), cộng/trừ vào logits & spec
  * #9  CheckpointQuantizer: nén checkpoint xuống int8 (chỉ giữ weight, bỏ optimizer/EMA)
  * #15 ModelHealthCheck: chẩn đoán nhanh NaN/Inf, collapse token, ổn định loss
  * #19 SafeModeGuard: phát hiện RAM thấp / pin yếu và tự hạ cấu hình an toàn
"""
from __future__ import annotations

import json
import math
import os
import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence


# ============================================================================
# #2 Virtual Style LoRA
# ============================================================================
DEFAULT_STYLE_VECTORS: Dict[str, Dict] = {
    "lofi": {
        "temperature_delta": -0.05,
        "rep_penalty_delta": 0.03,
        "density_mult": 0.80,
        "bpm_hint": 80,
        "mood_hint": "chill",
        "swing": 0.15,
        "token_bias": {},
    },
    "epic": {
        "temperature_delta": 0.04,
        "rep_penalty_delta": 0.05,
        "density_mult": 1.25,
        "bpm_hint": 120,
        "mood_hint": "epic",
        "swing": 0.0,
        "token_bias": {},
    },
    "sad_piano": {
        "temperature_delta": -0.08,
        "rep_penalty_delta": 0.02,
        "density_mult": 0.72,
        "bpm_hint": 68,
        "mood_hint": "buồn",
        "swing": 0.0,
        "token_bias": {},
    },
    "edm": {
        "temperature_delta": 0.06,
        "rep_penalty_delta": 0.04,
        "density_mult": 1.35,
        "bpm_hint": 140,
        "mood_hint": "sôi động",
        "swing": 0.0,
        "token_bias": {},
    },
    "jazz": {
        "temperature_delta": 0.08,
        "rep_penalty_delta": 0.06,
        "density_mult": 1.05,
        "bpm_hint": 100,
        "mood_hint": "jazz",
        "swing": 0.25,
        "token_bias": {},
    },
}


class VirtualStyleLoRA:
    """#2 Vector phong cách ảo siêu nhẹ lưu bằng JSON."""

    def __init__(self, name: str = "lofi", vector: Optional[Dict] = None,
                 strength: float = 1.0):
        self.name = name
        base = DEFAULT_STYLE_VECTORS.get(name.lower(), DEFAULT_STYLE_VECTORS["lofi"])
        self.vector: Dict = dict(base if vector is None else {**base, **vector})
        self.strength = float(strength)

    def apply_to_spec(self, spec):
        """Điều chỉnh MusicSpec theo phong cách."""
        s = self.strength
        spec.temperature = max(0.5, min(1.4, spec.temperature + self.vector.get("temperature_delta", 0.0) * s))
        spec.rep_penalty = max(1.05, min(1.6, spec.rep_penalty + self.vector.get("rep_penalty_delta", 0.0) * s))
        dens_mult = 1.0 + (self.vector.get("density_mult", 1.0) - 1.0) * s
        spec.density = max(0.4, min(2.0, spec.density * dens_mult))
        if "swing" in self.vector:
            spec.swing = max(0.0, min(0.5, self.vector["swing"] * s))
        return spec

    def make_logits_processor(self):
        """Cộng/trừ token_bias vào logits nếu có."""
        bias: Dict[int, float] = {
            int(k): float(v) * self.strength
            for k, v in self.vector.get("token_bias", {}).items()
        }
        if not bias:
            return lambda _idx, logits: logits

        def processor(_idx, logits):
            max_id = logits.size(-1)
            for tid, delta in bias.items():
                if 0 <= tid < max_id:
                    logits[:, tid] = logits[:, tid] + delta
            return logits

        return processor

    def save(self, path: str | Path) -> Path:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"name": self.name, "vector": self.vector, "strength": self.strength},
                                ensure_ascii=False, indent=2), encoding="utf-8")
        return p

    @classmethod
    def load(cls, path: str | Path) -> "VirtualStyleLoRA":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(name=data.get("name", "custom"),
                   vector=data.get("vector", {}),
                   strength=data.get("strength", 1.0))


# ============================================================================
# #9 Int8 Weight-Only Checkpoint Quantization
# ============================================================================
class CheckpointQuantizer:
    """#9 Nén checkpoint xuống int8 (loại optimizer/EMA) cho điện thoại."""

    @staticmethod
    def quantize_to_int8(ckpt_path: str | Path, out_path: Optional[str | Path] = None) -> Dict:
        """Lượng tử hoá per-tensor int8 weight-only. Trả về dict thống kê dung lượng."""
        import torch

        src = Path(ckpt_path)
        if not src.exists():
            raise FileNotFoundError(f"Không tìm thấy checkpoint: {src}")
        dst = Path(out_path) if out_path else src.with_name(src.stem + "_int8.pt")

        ck = torch.load(str(src), map_location="cpu", weights_only=False)
        raw_sd = ck["model"] if "model" in ck else ck

        q_sd = {}
        scales = {}
        for k, v in raw_sd.items():
            clean_k = k[10:] if k.startswith("_orig_mod.") else k
            if hasattr(v, "is_floating_point") and v.is_floating_point() and v.numel() > 0:
                vf = v.detach().float()
                max_abs = float(vf.abs().max().item())
                scale = max(max_abs / 127.0, 1e-8)
                q_sd[clean_k] = torch.clamp(torch.round(vf / scale), -127, 127).to(torch.int8)
                scales[clean_k] = scale
            else:
                q_sd[clean_k] = v

        slim_int8 = {
            "model_int8": q_sd,
            "scales": scales,
            "quantized": "int8_per_tensor",
            "vocab_size": ck.get("vocab_size"),
            "seq_len": ck.get("seq_len"),
            "dim": ck.get("dim"),
            "layers": ck.get("layers"),
            "n_heads": ck.get("n_heads"),
            "n_kv_heads": ck.get("n_kv_heads"),
            "ff_mult": ck.get("ff_mult"),
            "step": ck.get("step", 0),
        }
        tmp = str(dst) + ".tmp"
        torch.save(slim_int8, tmp)
        os.replace(tmp, str(dst))

        sz_before = src.stat().st_size
        sz_after = dst.stat().st_size
        saved_pct = 100.0 * (1.0 - sz_after / max(sz_before, 1))
        return {
            "src": str(src),
            "dst": str(dst),
            "size_before_mb": round(sz_before / 1e6, 2),
            "size_after_mb": round(sz_after / 1e6, 2),
            "saved_pct": round(saved_pct, 1),
        }

    @staticmethod
    def dequantize_state_dict(ck_int8: Dict, dtype=None) -> Dict:
        """Giải nén state_dict int8 về float để load vào MicroMusic."""
        import torch

        target_dtype = dtype or torch.float32
        scales = ck_int8.get("scales", {})
        sd = {}
        for k, v in ck_int8["model_int8"].items():
            if k in scales:
                sd[k] = (v.float() * float(scales[k])).to(target_dtype)
            else:
                sd[k] = v
        return sd


# ============================================================================
# #15 On-Device Model Health Check
# ============================================================================
@dataclass
class HealthReport:
    healthy: bool = True
    has_nan_inf: bool = False
    collapsed: bool = False
    avg_loss: Optional[float] = None
    entropy: Optional[float] = None
    top1_prob: Optional[float] = None
    recommended_temp_delta: float = 0.0
    recommended_rep_delta: float = 0.0
    warnings: List[str] = field(default_factory=list)


class ModelHealthCheck:
    """#15 Chẩn đoán nhanh model trên 5-10 batch nhỏ trước khi sinh nhạc."""

    @staticmethod
    def inspect_logits(logits_list: Sequence) -> HealthReport:
        """Kiểm tra thuần Python/numpy/torch trên danh sách vector logits."""
        report = HealthReport()
        if not logits_list:
            report.warnings.append("Không có mẫu logits để kiểm tra.")
            return report

        entropies = []
        top1s = []
        for row in logits_list:
            vals = list(row.tolist() if hasattr(row, "tolist") else row)
            if any(not math.isfinite(float(x)) for x in vals):
                report.has_nan_inf = True
                report.healthy = False
                report.warnings.append("Phát hiện NaN/Inf trong logits!")
                break
            m = max(vals)
            exps = [math.exp(float(x) - m) for x in vals]
            z = sum(exps) or 1.0
            probs = [e / z for e in exps]
            top1s.append(max(probs))
            entropies.append(-sum(p * math.log(max(p, 1e-12)) for p in probs))

        if entropies:
            report.entropy = round(sum(entropies) / len(entropies), 3)
            report.top1_prob = round(sum(top1s) / len(top1s), 3)
            if report.entropy < 0.8 or report.top1_prob > 0.85:
                report.collapsed = True
                report.healthy = False
                report.recommended_temp_delta = +0.15
                report.recommended_rep_delta = +0.15
                report.warnings.append(
                    f"Phân phối token có dấu hiệu sụp (entropy={report.entropy}, top1={report.top1_prob}) → tăng temperature & rep_penalty"
                )
            elif report.entropy > 7.5:
                report.recommended_temp_delta = -0.15
                report.warnings.append(
                    f"Entropy quá cao ({report.entropy}) → model chưa tự tin, nên hạ temperature"
                )
        return report

    @classmethod
    def run_quick(cls, model, prompt_tokens: Sequence[int], device: str = "cpu",
                  n_steps: int = 6) -> HealthReport:
        """Chạy nhanh n_steps forward trên model để kiểm tra sức khoẻ."""
        import torch

        model.eval()
        idx = torch.tensor([list(prompt_tokens)], dtype=torch.long, device=device)
        logits_samples = []
        with torch.no_grad():
            for _ in range(max(1, int(n_steps))):
                logits, _, _ = model(idx[:, -min(idx.size(1), 64):], use_cache=False)
                last = logits[0, -1, :].float().cpu()
                logits_samples.append(last)
                next_tok = int(torch.argmax(last).item())
                idx = torch.cat([idx, torch.tensor([[next_tok]], device=device)], dim=1)
        return cls.inspect_logits(logits_samples)


# ============================================================================
# #19 Safe Mode for Low-Resource Mobile Devices
# ============================================================================
@dataclass
class DeviceStatus:
    ram_total_mb: Optional[int] = None
    ram_available_mb: Optional[int] = None
    battery_pct: Optional[int] = None
    is_charging: Optional[bool] = None
    safe_mode: bool = False
    reasons: List[str] = field(default_factory=list)


class SafeModeGuard:
    """#19 Tự phát hiện RAM < 2GB hoặc pin < 20% để bật Safe Mode."""

    LOW_RAM_MB = 2048
    LOW_BATTERY_PCT = 20

    @staticmethod
    def _read_ram_mb():
        total = avail = None
        meminfo = Path("/proc/meminfo")
        if meminfo.exists():
            try:
                for line in meminfo.read_text(encoding="utf-8", errors="ignore").splitlines():
                    if line.startswith("MemTotal:"):
                        total = int(line.split()[1]) // 1024
                    elif line.startswith("MemAvailable:"):
                        avail = int(line.split()[1]) // 1024
            except Exception:
                pass
        return total, avail

    @staticmethod
    def _read_battery():
        # 1. Thử Termux API nếu có
        try:
            out = subprocess.check_output(
                ["termux-battery-status"], timeout=2, stderr=subprocess.DEVNULL
            ).decode("utf-8", errors="ignore")
            data = json.loads(out)
            pct = int(data.get("percentage")) if "percentage" in data else None
            charging = str(data.get("status", "")).upper() in ("CHARGING", "FULL")
            return pct, charging
        except Exception:
            pass

        # 2. Linux sysfs fallback
        ps_root = Path("/sys/class/power_supply")
        if ps_root.exists():
            for bat in ps_root.glob("BAT*"):
                try:
                    cap = bat / "capacity"
                    st = bat / "status"
                    pct = int(cap.read_text().strip()) if cap.exists() else None
                    charging = st.read_text().strip().lower() in ("charging", "full") if st.exists() else None
                    return pct, charging
                except Exception:
                    continue
        return None, None

    @classmethod
    def check(cls, force: bool = False) -> DeviceStatus:
        ram_total, ram_avail = cls._read_ram_mb()
        bat_pct, charging = cls._read_battery()
        reasons = []
        if force:
            reasons.append("Người dùng bật --safe-mode")
        if ram_avail is not None and ram_avail < cls.LOW_RAM_MB:
            reasons.append(f"RAM khả dụng thấp ({ram_avail} MB < {cls.LOW_RAM_MB} MB)")
        if bat_pct is not None and bat_pct < cls.LOW_BATTERY_PCT and not charging:
            reasons.append(f"Pin yếu ({bat_pct}% < {cls.LOW_BATTERY_PCT}%)")
        return DeviceStatus(
            ram_total_mb=ram_total,
            ram_available_mb=ram_avail,
            battery_pct=bat_pct,
            is_charging=charging,
            safe_mode=bool(reasons),
            reasons=reasons,
        )

    @classmethod
    def apply(cls, args, spec=None, force: bool = False) -> DeviceStatus:
        """Hạ cấu hình an toàn nếu thiết bị yếu."""
        status = cls.check(force=force)
        if not status.safe_mode:
            return status

        if hasattr(args, "batch") and args.batch is not None:
            args.batch = min(int(args.batch), 2)
        if hasattr(args, "duration") and args.duration is not None:
            args.duration = min(float(args.duration), 20.0)
        if spec is not None:
            spec.duration_sec = min(float(getattr(spec, "duration_sec", 30.0)), 20.0)
            spec.use_counter_melody = False
        return status

    @staticmethod
    def status_dict(status: DeviceStatus) -> Dict:
        return asdict(status)
