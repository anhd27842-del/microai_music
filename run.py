"""run.py - Entry point với menu chính chuyên nghiệp."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


def main():
    if len(sys.argv) > 1:
        from music_engine import cli as cli_mod
        cli_mod.main(sys.argv[1:])
        return

    from music_engine import ui
    from music_engine.ui import Menu, C, c

    ui.print_banner(short=True)

    # Kiểm tra nhanh thư viện
    try:
        import torch
        torch_ok = True
    except Exception:
        torch_ok = False

    try:
        import microai_music
        microai_ok = True
    except Exception:
        microai_ok = False

    if not torch_ok or not microai_ok:
        ui.warning("Thiếu torch hoặc microai_music — chỉ chạy được FALLBACK")
        options = [
            ("fallback", "Chạy FALLBACK (thuần Python)", "Không cần model/checkpoint"),
            ("check", "Kiểm tra môi trường", "Xem chi tiết thư viện thiếu"),
        ]
    else:
        options = [
            ("menu", "🎼 Sáng tác mới (menu tương tác)",
             "Chọn preset, nhạc cụ, số candidate..."),
            ("chat", "💬 Chat mode",
             "Nhập ý tưởng → sinh nhạc → phản hồi → lặp lại"),
            ("cli", "⚡ Chạy nhanh với tham số",
             "Truyền --idea, --duration, --batch..."),
            ("fallback", "🧪 FALLBACK (thuần Python)",
             "Không cần model/checkpoint"),
            ("check", "🔍 Kiểm tra môi trường",
             "Xem thư viện, GPU, soundfont..."),
        ]

    menu = Menu("AI MUSIC STUDIO 18.0", options,
                back_label="Thoát", icon="🎛️", color=C.BRIGHT_MAGENTA)
    choice = menu.ask()

    if choice == "__back__":
        print(c("  👋 Tạm biệt!", C.BRIGHT_CYAN))
        return

    from music_engine import cli as cli_mod
    parser = cli_mod.build_parser()

    if choice == "menu":
        # Menu tương tác đầy đủ
        args = parser.parse_args([])
        args = cli_mod.interactive_menu(args)
        sys.argv = ["run.py"] + _args_to_argv(args)
        cli_mod.main(sys.argv[1:])

    elif choice == "chat":
        args = parser.parse_args(["--chat"])
        cli_mod.main(["--chat"])

    elif choice == "cli":
        print(c("\n  💡 Ví dụ lệnh:", C.CYAN, C.BOLD))
        print(c("     python run.py --idea 'nhạc piano nhẹ nhàng' "
                "--batch 5 --duration 30", C.GRAY))
        print(c("     python run.py --ckpt ./run/best.pt --idea 'EDM sôi động' "
                "--batch 10", C.GRAY))
        print(c("     python run.py --fallback --idea 'piano'", C.GRAY))
        print()
        print(c("  ⚠️  Mode này chỉ hiển thị hướng dẫn.", C.BRIGHT_YELLOW))
        print(c("  👉 Thoát và chạy lệnh python trực tiếp.", C.BRIGHT_YELLOW))

    elif choice == "fallback":
        args = parser.parse_args(["--fallback"])
        cli_mod.main(["--fallback"])

    elif choice == "check":
        cli_mod.check_libraries()


def _args_to_argv(args) -> list[str]:
    """Chuyển Namespace → list argv để gọi lại main()."""
    negatable = {"mp3", "bar_snap"}
    out = []
    for k, v in vars(args).items():
        if v is None:
            continue
        flag = "--" + k.replace("_", "-")
        if isinstance(v, bool):
            if v:
                out.append(flag)
            elif k in negatable:
                out.append("--no-" + k.replace("_", "-"))
        else:
            out.extend([flag, str(v)])
    return out


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n  👋 Đã huỷ.")
        sys.exit(0)