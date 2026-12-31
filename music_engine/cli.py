"""CLI - Giao diện dòng lệnh & menu tương tác cho AI Music Studio 18.0."""
from __future__ import annotations

import argparse
import importlib
import shutil
import sys
from pathlib import Path
from typing import Optional

from . import ui
from .constants import INSTRUMENTS, KEY_ROOTS, SCALES
from .ui import C, Menu, c

# ============================================================================
# PRESETS & OPTIONS (dùng cho interactive_menu & CLI)
# ============================================================================
QUALITY_PRESETS = {
    "mượt": {
        "description": "Cân bằng, tự nhiên, ít nhảy quãng (khuyến nghị)",
        "temperature": 0.85,
        "rep_penalty": 1.15,
        "top_p": 0.92,
        "top_k": 40,
        "density": 0.9,
        "bar_snap": True,
        "max_leap": 9,
    },
    "sáng tạo": {
        "description": "Đa dạng giai điệu hơn, bất ngờ hơn",
        "temperature": 1.05,
        "rep_penalty": 1.18,
        "top_p": 0.95,
        "top_k": 60,
        "density": 1.1,
        "bar_snap": False,
        "max_leap": 12,
    },
    "ổn định": {
        "description": "An toàn, dễ nghe, bám sát thang âm",
        "temperature": 0.70,
        "rep_penalty": 1.12,
        "top_p": 0.88,
        "top_k": 32,
        "density": 0.8,
        "bar_snap": True,
        "max_leap": 7,
    },
    "năng lượng": {
        "description": "Dày nốt, phù hợp EDM/Pop/Rock sôi động",
        "temperature": 0.95,
        "rep_penalty": 1.10,
        "top_p": 0.94,
        "top_k": 50,
        "density": 1.35,
        "bar_snap": True,
        "max_leap": 12,
    },
}

_INST_DESC = {
    "piano": "Dương cầm acoustic ấm áp",
    "epiano": "Electric piano mềm mại (lofi/jazz)",
    "strings": "Dàn dây du dương, kịch tính",
    "synth": "Synth điện tử hiện đại",
    "pad": "Pad nền ambient rộng",
    "guitar": "Guitar mộc tự nhiên",
    "bass": "Bass trầm làm nền",
    "organ": "Organ cổ điển dày tiếng",
}
INSTRUMENT_OPTIONS = [
    (k, k.capitalize(), _INST_DESC.get(k, "")) for k in INSTRUMENTS.keys()
]

MOOD_OPTIONS = [
    ("thư giãn", "Thư giãn", "Nhẹ nhàng, êm dịu, dễ chịu"),
    ("vui", "Vui tươi", "Sáng sủa, tích cực, giàu năng lượng"),
    ("buồn", "Buồn / U sầu", "Trầm lắng, sâu lắng, cảm xúc"),
    ("sôi động", "Sôi động", "Nhanh, bùng nổ, nhiều nhịp điệu"),
    ("lãng mạn", "Lãng mạn", "Mềm mại, tình cảm"),
    ("epic", "Epic / Hào hùng", "Hoành tráng, kịch tính"),
    ("huyền bí", "Huyền bí", "Ma mị, lạ tai"),
]

KEY_OPTIONS = list(KEY_ROOTS.keys())
SCALE_OPTIONS = list(SCALES.keys())

STRUCTURE_OPTIONS = [
    ("ballad", "Ballad", "intro → verse → chorus → bridge → outro"),
    ("pop", "Pop", "intro → verse → chorus → verse → chorus"),
    ("edm", "EDM", "intro → build → drop → break → drop"),
    ("classical", "Classical", "intro → theme → variation → coda"),
]


# ============================================================================
# PARSER
# ============================================================================
def build_parser() -> argparse.ArgumentParser:
    """Tạo ArgumentParser cho AI Music Studio 18.0."""
    parser = argparse.ArgumentParser(
        prog="run.py",
        description="AI Music Studio 18.0 - Modular Edition",
    )

    # Đầu vào / đầu ra
    parser.add_argument("--idea", type=str, default=None,
                        help="Mô tả ý tưởng âm nhạc")
    parser.add_argument("--ckpt", type=str, default=None,
                        help="Đường dẫn checkpoint .pt / .pt.gz")
    parser.add_argument("--out-dir", type=str, default="./output",
                        help="Thư mục lưu kết quả (mặc định: ./output)")
    parser.add_argument("--soundfont", type=str, default=None,
                        help="Đường dẫn file soundfont .sf2")

    # Preset & sampling
    parser.add_argument("--quality-preset", type=str, default=None,
                        choices=list(QUALITY_PRESETS.keys()),
                        help="Preset chất lượng sinh nhạc")
    parser.add_argument("--temperature", type=float, default=None,
                        help="Nhiệt độ sampling (mặc định theo preset/idea)")
    parser.add_argument("--rep-penalty", type=float, default=None,
                        help="Hệ số phạt lặp token")
    parser.add_argument("--top-p", type=float, default=None,
                        help="Nucleus sampling top-p")
    parser.add_argument("--top-k", type=int, default=None,
                        help="Top-k sampling")
    parser.add_argument("--density", type=float, default=None,
                        help="Mật độ nốt")
    parser.add_argument("--bar-snap", action=argparse.BooleanOptionalAction,
                        default=None, help="Căn nốt theo ô nhịp")
    parser.add_argument("--max-leap", type=int, default=None,
                        help="Bước nhảy quãng tối đa (bán cung)")

    # Thông số nhạc lý
    parser.add_argument("--instrument", type=str, default=None,
                        choices=list(INSTRUMENTS.keys()),
                        help="Nhạc cụ chính")
    parser.add_argument("--mood", type=str, default=None,
                        help="Cảm xúc bài nhạc")
    parser.add_argument("--bpm", type=int, default=None,
                        help="Nhịp độ BPM (60-200)")
    parser.add_argument("--key", type=str, default=None,
                        choices=KEY_OPTIONS, help="Tông (key)")
    parser.add_argument("--scale", type=str, default=None,
                        choices=SCALE_OPTIONS, help="Thang âm (scale)")
    parser.add_argument("--structure", type=str, default=None,
                        choices=[k for k, _, _ in STRUCTURE_OPTIONS],
                        help="Cấu trúc bài hát")

    # Cấu hình batch / output
    parser.add_argument("--duration", type=float, default=30.0,
                        help="Độ dài bài nhạc (giây, mặc định: 30)")
    parser.add_argument("--batch", type=int, default=5,
                        help="Số candidate sinh ra (mặc định: 5)")
    parser.add_argument("--seed", type=int, default=None,
                        help="Seed ngẫu nhiên")
    parser.add_argument("--mp3", action=argparse.BooleanOptionalAction,
                        default=True, help="Xuất file MP3 (mặc định: bật)")
    parser.add_argument("--keep-all", action="store_true",
                        help="Giữ tất cả candidate")
    parser.add_argument("--min-duration", type=float, default=5.0,
                        help="Độ dài tối thiểu (giây)")
    parser.add_argument("--min-bar-align", type=float, default=0.05,
                        help="Ngưỡng căn ô nhịp tối thiểu")
    parser.add_argument("--max-jump", type=float, default=0.5,
                        help="Tỉ lệ nhảy quãng tối đa")

    # Chế độ chạy
    parser.add_argument("--fallback", action="store_true",
                        help="Chạy chế độ thuần Python (không cần model/torch)")
    parser.add_argument("--chat", action="store_true",
                        help="Chế độ chat / đồng sáng tác tương tác")
    parser.add_argument("--menu", action="store_true",
                        help="Mở menu cấu hình tương tác")
    parser.add_argument("--check", action="store_true",
                        help="Kiểm tra thư viện & môi trường")

    # Tính năng v20.0 (Mobile-first)
    parser.add_argument("--chords", type=str, default=None,
                        help="Vòng hợp âm guided decoding (vd: C-Am-F-G)")
    parser.add_argument("--style", type=str, default=None,
                        help="Phong cách Virtual Style LoRA (lofi, epic, sad_piano, edm, jazz)")
    parser.add_argument("--steering", type=str, default=None,
                        help="Điều hướng ngôn ngữ tự nhiên (vd: 'buồn hơn, thêm trống nhẹ')")
    parser.add_argument("--safe-mode", action="store_true",
                        help="Ép bật Safe Mode cho điện thoại yếu")
    parser.add_argument("--self-play", action="store_true",
                        help="Chạy self-play 3 bản ngắn để chọn seed tốt nhất")
    parser.add_argument("--session-save", type=str, default=None,
                        help="Lưu phiên sáng tác với ID chỉ định")
    parser.add_argument("--session-load", type=str, default=None,
                        help="Mở lại phiên sáng tác đã lưu")
    parser.add_argument("--dashboard", action="store_true",
                        help="Hiển thị bảng thống kê SQLite cục bộ")
    parser.add_argument("--mobile-ui", action="store_true",
                        help="Mở giao diện Quick Studio tối giản 1 màn hình")
    parser.add_argument("--quantize-int8", type=str, default=None,
                        help="Nén file checkpoint .pt sang int8 cho điện thoại")

    return parser


# ============================================================================
# ENVIRONMENT CHECK
# ============================================================================
def check_libraries():
    """Kiểm tra thư viện Python, GPU, fluidsynth, ffmpeg và soundfont."""
    ui.header("KIỂM TRA MÔI TRƯỜNG", "🔍", C.BRIGHT_CYAN)

    rows = []
    checks = [
        ("torch", "PyTorch (chạy model neural)"),
        ("numpy", "NumPy (xử lý số học)"),
        ("miditok", "MidiTok (decode REMI)"),
        ("mido", "Mido (tuỳ chọn đọc/ghi MIDI)"),
        ("microai_music", "Module model MicroMusic"),
    ]
    for mod_name, desc in checks:
        try:
            mod = importlib.import_module(mod_name)
            ver = getattr(mod, "__version__", "OK")
            status = c("✅ OK", C.BRIGHT_GREEN)
            detail = f"{ver} · {desc}"
        except Exception:
            status = c("❌ Thiếu", C.BRIGHT_RED)
            detail = desc
        rows.append([mod_name, status, detail])

    for tool, desc in [
        ("fluidsynth", "Tổng hợp MIDI → WAV"),
        ("ffmpeg", "Chuyển WAV → MP3"),
    ]:
        found = shutil.which(tool)
        status = c("✅ OK", C.BRIGHT_GREEN) if found else c("❌ Thiếu", C.BRIGHT_RED)
        rows.append([tool, status, found or desc])

    ui.table(["Thành phần", "Trạng thái", "Chi tiết"], rows,
             col_widths=[16, 12, 48], color=C.CYAN)

    print()
    try:
        import torch
        if torch.cuda.is_available():
            ui.success(f"GPU CUDA: {torch.cuda.get_device_name(0)}")
        else:
            ui.info("Không có CUDA GPU — model sẽ chạy trên CPU.")
    except Exception:
        ui.warning("PyTorch chưa cài — chỉ dùng được chế độ FALLBACK (thuần Python).")

    try:
        from .mp3_converter import MP3Converter
        sf = MP3Converter.find_soundfont()
        if sf:
            ui.success(f"Soundfont: {sf}")
        else:
            ui.warning("Chưa tìm thấy soundfont .sf2 (không thể xuất MP3).")
    except Exception as e:
        ui.warning(f"Không kiểm tra được soundfont: {e}")


# ============================================================================
# INTERACTIVE MENU
# ============================================================================
def interactive_menu(args):
    """Menu chỉnh sửa nhạc chuyên nghiệp (FIXED: có số candidate)."""
    ui.print_banner(short=True)

    # ---- BƯỚC 1: Ý tưởng ----
    ui.header("BƯỚC 1/6 · Ý TƯỞNG ÂM NHẠC", "🎼", C.BRIGHT_CYAN)
    idea = ui.prompt("Mô tả ý tưởng của bạn",
                     args.idea or "nhạc piano nhẹ nhàng thư giãn")
    args.idea = idea

    # ---- BƯỚC 2: Preset chất lượng ----
    preset_opts = []
    for name, cfg in QUALITY_PRESETS.items():
        preset_opts.append((name, name.capitalize(), cfg["description"]))
    menu = Menu("BƯỚC 2/6 · CHẤT LƯỢNG NHẠC", preset_opts,
                back_label="Dùng mặc định (mượt)")
    preset_name = menu.ask()
    if preset_name == "__back__":
        preset_name = "mượt"
    preset = QUALITY_PRESETS[preset_name]
    args.quality_preset = preset_name
    args.temperature = preset["temperature"]
    args.rep_penalty = preset["rep_penalty"]
    args.top_p = preset["top_p"]
    args.top_k = preset["top_k"]
    args.density = preset["density"]
    args.bar_snap = preset.get("bar_snap", False)
    args.max_leap = preset.get("max_leap", 12)
    ui.success(f"Đã áp dụng preset '{preset_name}'")

    # ---- BƯỚC 3: Nhạc cụ + Cảm xúc ----
    inst_menu = Menu("BƯỚC 3/6 · NHẠC CỤ", INSTRUMENT_OPTIONS,
                     back_label="Giữ mặc định")
    inst = inst_menu.ask()
    args.instrument = inst if inst != "__back__" else (args.instrument or "piano")

    mood_menu = Menu("CẢM XÚC", MOOD_OPTIONS, back_label="Giữ mặc định")
    mood = mood_menu.ask()
    args.mood = mood if mood != "__back__" else (args.mood or "thư giãn")

    # ---- BƯỚC 4: Nhịp độ + Tông + Thang âm ----
    ui.header("BƯỚC 4/6 · NHỊP ĐỘ & TÔNG", "🎵", C.BRIGHT_CYAN)
    args.bpm = int(ui.prompt("BPM (60-200)",
                             str(args.bpm or 80),
                             lambda v: 60 <= int(v) <= 200))

    key_menu = Menu("TÔNG (KEY)",
                    [(k, k, "") for k in KEY_OPTIONS],
                    back_label="Mặc định (C)")
    key = key_menu.ask()
    args.key = key if key != "__back__" else (args.key or "C")

    scale_menu = Menu("THANG ÂM (SCALE)",
                      [(s, s.capitalize(), "") for s in SCALE_OPTIONS],
                      back_label="Mặc định (major)")
    scale = scale_menu.ask()
    args.scale = scale if scale != "__back__" else (args.scale or "major")

    # ---- BƯỚC 5: Cấu trúc ----
    struct_menu = Menu("BƯỚC 5/6 · CẤU TRÚC BÀI HÁT", STRUCTURE_OPTIONS,
                       back_label="Mặc định (ballad)")
    struct = struct_menu.ask()
    args.structure = struct if struct != "__back__" else (args.structure or "ballad")

    # ---- BƯỚC 6: Cấu hình đầu ra (CÓ SỐ CANDIDATE!) ----
    ui.header("BƯỚC 6/6 · CẤU HÌNH ĐẦU RA", "⚙️", C.BRIGHT_CYAN)

    args.duration = float(ui.prompt(
        "Độ dài (giây, 10-180)",
        str(args.duration or 30.0),
        lambda v: 10 <= float(v) <= 180))

    # FIX: LUÔN HỎI SỐ CANDIDATE với giải thích rõ
    print()
    ui.info("Số candidate = số phiên bản nhạc sẽ sinh để chấm điểm và chọn bản tốt nhất")
    ui.bullet("1-3: nhanh, ít lựa chọn")
    ui.bullet("4-6: cân bằng (khuyến nghị)")
    ui.bullet("7-12: chậm, nhiều lựa chọn chất lượng cao")
    print()
    args.batch = int(ui.prompt(
        "Số candidate (1-20)",
        str(args.batch or 5),
        lambda v: 1 <= int(v) <= 20))
    ui.success(f"Sẽ sinh {args.batch} candidate")

    args.mp3 = ui.confirm("Xuất MP3?", default=True)

    # ---- Tổng kết ----
    print()
    ui.box("📋 TỔNG KẾT CẤU HÌNH", [
        f"{c('Ý tưởng', C.CYAN)}: {args.idea}",
        f"{c('Preset', C.CYAN)}: {args.quality_preset}",
        f"{c('Nhạc cụ', C.CYAN)}: {args.instrument}",
        f"{c('Cảm xúc', C.CYAN)}: {args.mood}",
        f"{c('BPM', C.CYAN)}: {args.bpm}",
        f"{c('Tông', C.CYAN)}: {args.key} / {args.scale}",
        f"{c('Cấu trúc', C.CYAN)}: {args.structure}",
        f"{c('Độ dài', C.CYAN)}: {args.duration}s",
        f"{c('Số candidate', C.BRIGHT_YELLOW, C.BOLD)}: {args.batch}",
        f"{c('MP3', C.CYAN)}: {'Bật' if args.mp3 else 'Tắt'}",
    ], color=C.BRIGHT_GREEN)

    if not ui.confirm("Bắt đầu sinh nhạc?", default=True):
        print(c("  ❌ Đã huỷ.", C.BRIGHT_RED))
        sys.exit(0)
    return args


# ============================================================================
# HELPERS & MAIN ENTRY POINT
# ============================================================================
def _build_spec(args):
    """Tạo MusicSpec từ args (kết hợp IdeaParser + override người dùng)."""
    from .spec import IdeaParser

    idea = args.idea or "nhạc piano nhẹ nhàng thư giãn"
    spec = IdeaParser.parse(idea)

    if args.quality_preset and args.quality_preset in QUALITY_PRESETS:
        preset = QUALITY_PRESETS[args.quality_preset]
        spec.temperature = preset["temperature"]
        spec.rep_penalty = preset["rep_penalty"]
        spec.top_p = preset["top_p"]
        spec.top_k = preset["top_k"]
        spec.density = preset["density"]
        spec.bar_snap = preset.get("bar_snap", False)
        spec.max_leap = preset.get("max_leap", 12)

    if args.instrument:
        spec.instrument = args.instrument
    if args.mood:
        spec.mood = args.mood
    if args.bpm is not None:
        spec.bpm = int(args.bpm)
    if args.key:
        spec.key = args.key
        spec.root_pitch = KEY_ROOTS.get(args.key, 60)
    if args.scale:
        spec.scale_type = args.scale
    if args.structure:
        spec.structure = args.structure
        spec.sections = IdeaParser._sections_for(args.structure)
    if args.duration is not None:
        spec.duration_sec = float(args.duration)
    if args.temperature is not None:
        spec.temperature = float(args.temperature)
    if args.rep_penalty is not None:
        spec.rep_penalty = float(args.rep_penalty)
    if args.top_p is not None:
        spec.top_p = float(args.top_p)
    if args.top_k is not None:
        spec.top_k = int(args.top_k)
    if args.density is not None:
        spec.density = float(args.density)
    if args.bar_snap is not None:
        spec.bar_snap = bool(args.bar_snap)
    if args.max_leap is not None:
        spec.max_leap = int(args.max_leap)
    return spec


def _find_default_ckpt() -> Optional[str]:
    """Tìm checkpoint .pt / .pt.gz mặc định trong thư mục dự án."""
    root = Path(__file__).resolve().parent.parent
    candidates = [
        root / "best.pt",
        root / "run" / "best.pt",
        root / "music_best.pt",
        Path.cwd() / "best.pt",
    ]
    for path in candidates:
        if path.exists():
            return str(path)
    for pattern in ("*.pt", "*.pt.gz"):
        found = sorted(root.glob(pattern))
        if found:
            return str(found[0])
    return None


def _load_model_bundle(args):
    """Load model/tok/decoder nếu có; trả về None nếu cần fallback."""
    if args.fallback:
        return None

    ckpt_path = args.ckpt or _find_default_ckpt()
    if not ckpt_path or not Path(ckpt_path).exists():
        ui.warning("Không tìm thấy checkpoint .pt → chuyển sang chế độ FALLBACK.")
        return None

    try:
        import torch
        import microai_music
        from .remi_decoder import RemiDecoder

        device = "cuda" if torch.cuda.is_available() else "cpu"
        ui.info(f"Đang tải model từ {ckpt_path} ({device})...")
        model, step, vocab_size, _ck = microai_music.load_ckpt(ckpt_path, device=device)
        tok = microai_music.make_tokenizer()
        if tok is None:
            ui.warning("Thiếu miditok tokenizer → chuyển sang chế độ FALLBACK.")
            return None
        _pad_id, bos_id, eos_id = microai_music.sync_special_ids(tok)
        decoder = RemiDecoder(tok)
        ui.success(f"Đã tải model (step={step}, vocab={vocab_size}, device={device})")
        return {
            "model": model,
            "tok": tok,
            "decoder": decoder,
            "bos_id": bos_id,
            "eos_id": eos_id,
            "device": device,
        }
    except Exception as e:
        ui.warning(f"Không tải được model ({e}) → chuyển sang chế độ FALLBACK.")
        return None


def _run_generation(args, spec, bundle=None, plan=None):
    """Chạy batch_generate_and_pick với model hoặc fallback."""
    from .batch_generator import batch_generate_and_pick

    use_fallback = args.fallback or (bundle is None)
    return batch_generate_and_pick(
        args,
        model=bundle["model"] if bundle else None,
        tok=bundle["tok"] if bundle else None,
        decoder=bundle["decoder"] if bundle else None,
        spec=spec,
        bos_id=bundle["bos_id"] if bundle else None,
        eos_id=bundle["eos_id"] if bundle else None,
        device=bundle["device"] if bundle else None,
        out_dir=Path(args.out_dir),
        n_candidates=max(1, int(args.batch or 5)),
        plan=plan,
        min_duration=args.min_duration,
        soundfont=args.soundfont,
        min_bar_align=args.min_bar_align,
        max_jump=args.max_jump,
        keep_all=args.keep_all,
        fallback=use_fallback,
    )


def _run_chat_mode(args):
    """Chế độ chat / đồng sáng tác tương tác."""
    from .cocreation import CoCreationSession
    from .planner import CognitivePlanner
    from .spell_corrector import VietnameseSpellCorrector

    ui.header("CHAT MODE · ĐỒNG SÁNG TÁC", "💬", C.BRIGHT_MAGENTA)
    ui.info("Nhập ý tưởng âm nhạc để sinh bài, hoặc gõ 'q' để thoát.")

    corrector = VietnameseSpellCorrector()
    bundle = _load_model_bundle(args)

    while True:
        print()
        idea = ui.prompt("Ý tưởng của bạn (hoặc 'q' để thoát)",
                         args.idea or "nhạc piano nhẹ nhàng thư giãn")
        if idea.strip().lower() in ("q", "quit", "exit", "thoat", "thoát"):
            print(c("  👋 Tạm biệt!", C.BRIGHT_CYAN))
            break

        args.idea = corrector.correct(idea) if hasattr(corrector, "correct") else idea
        spec = _build_spec(args)
        plan = CognitivePlanner.think(spec.idea, spec)

        session = CoCreationSession(plan, spec, corrector)
        if not session.run():
            continue

        _run_generation(args, spec, bundle=bundle, plan=plan)

        if not ui.confirm("Sáng tác thêm bài khác?", default=True):
            break


def main(argv=None):
    """Điểm vào CLI chính."""
    import time

    parser = build_parser()
    args = parser.parse_args(argv)

    if args.check:
        check_libraries()
        return 0

    if args.dashboard:
        from .memory_store import DashboardStore
        DashboardStore().render()
        return 0

    if args.quantize_int8:
        from .mobile_runtime import CheckpointQuantizer
        info = CheckpointQuantizer.quantize_to_int8(args.quantize_int8)
        ui.success(
            f"Đã nén int8: {info['dst']} "
            f"({info['size_before_mb']}MB → {info['size_after_mb']}MB, "
            f"tiết kiệm {info['saved_pct']}%)"
        )
        return 0

    if args.chat:
        _run_chat_mode(args)
        return 0

    if args.mobile_ui:
        from .v20_pipeline import quick_mobile_menu
        args = quick_mobile_menu(args)
    elif args.menu:
        args = interactive_menu(args)

    if args.session_load:
        from .memory_store import SessionStore
        sess = SessionStore().load(args.session_load)
        args.idea = args.idea or sess.get("idea")
        if args.seed is None:
            args.seed = sess.get("seed")
        ui.info(f"Đã tải phiên: {sess.get('session_id')} ({sess.get('idea')})")

    if not args.idea and args.fallback:
        args.idea = ui.prompt("Mô tả ý tưởng của bạn", "nhạc piano nhẹ nhàng thư giãn")

    spec = _build_spec(args)
    if args.seed is not None:
        spec.seed = int(args.seed)

    # Virtual Style LoRA (#2)
    if args.style:
        from .mobile_runtime import VirtualStyleLoRA
        VirtualStyleLoRA(args.style).apply_to_spec(spec)
        ui.info(f"Đã áp dụng Virtual Style LoRA: '{args.style}'")

    # Natural-language steering (#7)
    if args.steering:
        from .v20_pipeline import NaturalLanguageSteering
        changes = NaturalLanguageSteering.parse_and_apply(args.steering, spec)
        if changes:
            ui.info("Điều hướng: " + ", ".join(changes))

    # Safe Mode (#19)
    from .mobile_runtime import SafeModeGuard
    dev_status = SafeModeGuard.apply(args, spec=spec, force=args.safe_mode)
    if dev_status.safe_mode:
        ui.warning("Safe Mode bật: " + "; ".join(dev_status.reasons))

    # Self-Play (#11)
    if args.self_play:
        from .v20_pipeline import SelfPlaySelector
        sp = SelfPlaySelector.pick_best_seed(
            spec, n_trials=3, preview_sec=12.0,
            chord_progression=args.chords or "C-Am-F-G",
        )
        spec.seed = sp["best"]["seed"]
        ui.success(f"Self-play chọn seed={spec.seed} (score={sp['best']['score']}/100)")

    bundle = _load_model_bundle(args)
    t0 = time.time()
    result = _run_generation(args, spec, bundle=bundle)
    elapsed = time.time() - t0

    if result:
        # Lưu dashboard SQLite (#18)
        try:
            from .memory_store import DashboardStore
            best_score = result.get("best_score", {})
            DashboardStore().record(
                idea=spec.idea,
                score=best_score.get("total", 0.0),
                duration_sec=best_score.get("metrics", {}).get("duration_sec", spec.duration_sec),
                elapsed_sec=elapsed,
                midi_path=result.get("best_midi", ""),
                verdict=best_score.get("verdict", "PASS"),
                seed=getattr(spec, "seed", 42),
            )
        except Exception:
            pass

        # Lưu phiên sáng tác (#12)
        if args.session_save:
            from .memory_store import SessionStore
            p = SessionStore().save(
                args.session_save, idea=spec.idea, spec=spec,
                seed=getattr(spec, "seed", 42), result=result,
            )
            ui.success(f"Đã lưu phiên sáng tác: {p}")

    return 0 if result else 1


if __name__ == "__main__":
    raise SystemExit(main())
