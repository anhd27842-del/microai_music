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