#!/usr/bin/env python3
"""
export_onnx_mobile.py - Xuất & lượng tử hoá model MicroMusic (.pt -> .onnx -> int8).

Dùng cho GĐ 1 trong lộ trình đóng gói APK Android Offline:
  1. Load checkpoint .pt (chỉ giữ weights, bỏ optimizer/EMA).
  2. Export ONNX (opset 17, dynamic batch/seq_len).
  3. Dynamic INT8 quantization bằng onnxruntime.quantization.

Yêu cầu cài trên máy có PyTorch (PC hoặc Google Colab):
  pip install torch onnx onnxruntime
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


def _human_mb(path: Path) -> str:
    return f"{path.stat().st_size / (1024 * 1024):.1f} MB" if path.exists() else "N/A"


def export_and_quantize(ckpt_path: str, out_dir: str, seq_len: int = 256,
                        opset: int = 17, quantize_int8: bool = True) -> int:
    try:
        import torch
    except ImportError:
        print("Thiếu torch. Hãy chạy trên PC/Colab: pip install torch onnx onnxruntime")
        return 1

    try:
        import onnx  # noqa: F401
    except ImportError:
        print("Thiếu onnx. Hãy chạy: pip install onnx onnxruntime")
        return 1

    ckpt = Path(ckpt_path)
    if not ckpt.exists():
        print(f"Không tìm thấy checkpoint: {ckpt}")
        return 1

    repo_root = Path(__file__).resolve().parent.parent
    py_root = repo_root / "app" / "src" / "main" / "python"
    sys.path.insert(0, str(py_root if py_root.exists() else repo_root))
    from microai_music import load_ckpt  # type: ignore

    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    fp32_onnx = out_root / f"{ckpt.stem}_fp32.onnx"
    int8_onnx = out_root / f"{ckpt.stem}_int8.onnx"

    print(f"[1/3] Loading checkpoint: {ckpt} ({_human_mb(ckpt)})")
    model, step, vocab_size, _ck = load_ckpt(str(ckpt), device="cpu", use_ema=True)
    model.eval()
    print(f"      step={step}, vocab_size={vocab_size}, seq_len={seq_len}")

    dummy = torch.randint(0, max(10, vocab_size), (1, seq_len), dtype=torch.long)

    class _LogitsWrapper(torch.nn.Module):
        def __init__(self, m):
            super().__init__()
            self.m = m

        def forward(self, input_ids):
            out = self.m(input_ids)
            return out[0] if isinstance(out, tuple) else out

    print(f"[2/3] Exporting ONNX -> {fp32_onnx}")
    torch.onnx.export(
        _LogitsWrapper(model),
        dummy,
        str(fp32_onnx),
        input_names=["input_ids"],
        output_names=["logits"],
        dynamic_axes={
            "input_ids": {0: "batch", 1: "seq"},
            "logits": {0: "batch", 1: "seq"},
        },
        opset_version=opset,
    )
    print(f"      Done: {_human_mb(fp32_onnx)}")

    if quantize_int8:
        try:
            from onnxruntime.quantization import QuantType, quantize_dynamic
        except ImportError:
            print("Thiếu onnxruntime — dừng sau bước fp32 ONNX.")
            return 0
        print(f"[3/3] Quantizing INT8 -> {int8_onnx}")
        quantize_dynamic(
            model_input=str(fp32_onnx),
            model_output=str(int8_onnx),
            weight_type=QuantType.QInt8,
        )
        print(f"      Done: {_human_mb(int8_onnx)}")

    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Export MicroMusic .pt to ONNX & INT8 for mobile")
    ap.add_argument("--ckpt", required=True, help="Đường dẫn file checkpoint .pt / .pt.gz")
    ap.add_argument("--out-dir", default="./mobile_models", help="Thư mục lưu file .onnx")
    ap.add_argument("--seq-len", type=int, default=256, help="Độ dài chuỗi tối đa trên mobile (256-512)")
    ap.add_argument("--opset", type=int, default=17, help="ONNX opset version")
    ap.add_argument("--no-int8", action="store_true", help="Chỉ xuất fp32 ONNX, không quantize int8")
    args = ap.parse_args()
    return export_and_quantize(
        ckpt_path=args.ckpt,
        out_dir=args.out_dir,
        seq_len=args.seq_len,
        opset=args.opset,
        quantize_int8=not args.no_int8,
    )


if __name__ == "__main__":
    raise SystemExit(main())
