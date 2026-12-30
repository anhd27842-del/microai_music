"""UI - Giao diện terminal chuyên nghiệp cho AI Music Studio 18.0."""
from __future__ import annotations
import os
import sys
from typing import Optional

# ---- ANSI colors ----
class C:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    ITALIC = "\033[3m"
    UNDER = "\033[4m"

    # Foreground
    BLACK = "\033[30m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"
    GRAY = "\033[90m"
    BRIGHT_RED = "\033[91m"
    BRIGHT_GREEN = "\033[92m"
    BRIGHT_YELLOW = "\033[93m"
    BRIGHT_BLUE = "\033[94m"
    BRIGHT_MAGENTA = "\033[95m"
    BRIGHT_CYAN = "\033[96m"
    BRIGHT_WHITE = "\033[97m"

    # Background
    BG_BLACK = "\033[40m"
    BG_BLUE = "\033[44m"
    BG_CYAN = "\033[46m"
    BG_MAGENTA = "\033[45m"
    BG_GREEN = "\033[42m"
    BG_YELLOW = "\033[43m"


def _supports_color() -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    if not hasattr(sys.stdout, "isatty"):
        return False
    if not sys.stdout.isatty():
        return False
    if os.environ.get("TERM") == "dumb":
        return False
    return True


_COLOR_OK = _supports_color()


def c(text: str, *styles: str) -> str:
    """Áp dụng màu cho text nếu terminal hỗ trợ."""
    if not _COLOR_OK:
        return text
    return "".join(styles) + text + C.RESET


def term_width() -> int:
    try:
        return min(100, os.get_terminal_size().columns)
    except Exception:
        return 80


# ============================================================
# BANNER
# ============================================================
BANNER = r"""
   ___    ____    __  ____  __  ___           ______ __  __
  / _ |  /  _/   /  |/  / / / / _ \         / ___// / / /_  __
 / __ | _/ /    / /|_/ / / / / // /  ____   \__ \/ /_/ / / / /
/_/ |_|/___/   /_/  /_/ /_/ /____/  /___/  ___/ / __  / /_/ /
                                           /____/_/ /_/\____/
"""

BANNER_SHORT = r"""
╔══════════════════════════════════════════════════════════════╗
║   🎼  AI MUSIC STUDIO 18.0  ·  MODULAR EDITION  🎼          ║
║   ✦  Neural Composition · Music Theory · Multi-Track  ✦     ║
╚══════════════════════════════════════════════════════════════╝
"""


def print_banner(short: bool = True):
    """In banner chuyên nghiệp."""
    if not short:
        print(c(BANNER, C.BRIGHT_CYAN, C.BOLD))
    else:
        print(c(BANNER_SHORT, C.BRIGHT_CYAN, C.BOLD))
    print(c(f"   v18.0.0  ·  {os.name}  ·  Python {sys.version.split()[0]}",
            C.DIM, C.GRAY))
    print()


# ============================================================
# HEADER / SECTION
# ============================================================
def header(title: str, icon: str = "▸", color: str = C.BRIGHT_CYAN):
    """In header section với đường kẻ."""
    w = term_width()
    line = "─" * w
    print()
    print(c(line, color, C.DIM))
    print(c(f"  {icon}  {title}", color, C.BOLD))
    print(c(line, color, C.DIM))


def subheader(title: str, color: str = C.CYAN):
    print()
    print(c(f"  {title}", color, C.BOLD))
    print(c("  " + "─" * (term_width() - 2), color, C.DIM))


def success(msg: str):
    print(c(f"  ✅ {msg}", C.BRIGHT_GREEN))


def warning(msg: str):
    print(c(f"  ⚠️  {msg}", C.BRIGHT_YELLOW))


def error(msg: str):
    print(c(f"  ❌ {msg}", C.BRIGHT_RED))


def info(msg: str):
    print(c(f"  ℹ️  {msg}", C.BRIGHT_BLUE))


def bullet(msg: str, color: str = C.WHITE):
    print(c(f"   • {msg}", color))


def key_value(key: str, value: str, key_color: str = C.CYAN,
              val_color: str = C.WHITE, indent: int = 2):
    pad = " " * indent
    print(f"{pad}{c(key.ljust(18), key_color)}: {c(value, val_color)}")


# ============================================================
# BOX
# ============================================================
def box(title: str, lines: list[str], color: str = C.BRIGHT_CYAN):
    """Vẽ box chuyên nghiệp với tiêu đề."""
    w = term_width() - 4
    top = f"╔{'═' * w}╗"
    mid = f"╠{'═' * w}╣"
    bot = f"╚{'═' * w}╝"
    print()
    print(c(top, color, C.BOLD))
    print(c(f"║ {title}".ljust(w + 2) + "║", color, C.BOLD))
    print(c(mid, color))
    for line in lines:
        visible_len = len(strip_ansi(line))
        pad = max(0, w - visible_len - 1)
        print(c(f"║ ", color) + line + " " * pad + c("║", color))
    print(c(bot, color, C.BOLD))


def strip_ansi(s: str) -> str:
    import re
    return re.sub(r"\033\[[0-9;]*m", "", s)


# ============================================================
# MENU CHUYÊN NGHIỆP
# ============================================================
class Menu:
    """Menu tương tác chuyên nghiệp."""

    def __init__(self, title: str, options: list[tuple[str, str, str]],
                 back_label: str = "Quay lại", back_value: str = "__back__",
                 icon: str = "▸", color: str = C.BRIGHT_CYAN):
        """
        options: list of (key, label, description)
        """
        self.title = title
        self.options = options
        self.back_label = back_label
        self.back_value = back_value
        self.icon = icon
        self.color = color

    def render(self):
        header(self.title, self.icon, self.color)
        print()
        for i, (key, label, desc) in enumerate(self.options, 1):
            key_str = c(f"[{i}]", C.BRIGHT_YELLOW, C.BOLD)
            label_str = c(label, C.WHITE, C.BOLD)
            print(f"  {key_str}  {label_str}")
            if desc:
                print(f"       {c(desc, C.GRAY, C.ITALIC)}")
        print()
        print(c(f"  [0]  {self.back_label}", C.BRIGHT_MAGENTA))
        print()

    def ask(self) -> str:
        """Trả về key của option được chọn, hoặc back_value."""
        self.render()
        while True:
            try:
                v = input(c("  👉 Chọn: ", C.BRIGHT_GREEN, C.BOLD)).strip()
            except (EOFError, KeyboardInterrupt):
                return self.back_value
            if v == "0" or v == "":
                return self.back_value
            if v.isdigit():
                idx = int(v) - 1
                if 0 <= idx < len(self.options):
                    return self.options[idx][0]
            # Cho phép nhập trực tiếp key
            for key, _, _ in self.options:
                if v == key:
                    return key
            error(f"Lựa chọn không hợp lệ: '{v}'")


# ============================================================
# PROGRESS BAR
# ============================================================
def progress_bar(current: int, total: int, width: int = 40,
                 label: str = "", color: str = C.BRIGHT_GREEN) -> str:
    if total <= 0:
        return ""
    frac = min(1.0, max(0.0, current / total))
    filled = int(width * frac)
    bar = "█" * filled + "░" * (width - filled)
    pct = int(frac * 100)
    out = f"  {label} {c(bar, color)} {pct:3d}%"
    return out


# ============================================================
# TABLE
# ============================================================
def table(headers: list[str], rows: list[list[str]],
          col_widths: Optional[list[int]] = None,
          color: str = C.CYAN):
    """In bảng chuyên nghiệp."""
    if not rows:
        return
    n = len(headers)
    if col_widths is None:
        col_widths = [max(len(str(headers[i])),
                          max(len(str(r[i])) for r in rows))
                      for i in range(n)]
    # Header
    line = "  " + "  ".join(c(str(h).ljust(col_widths[i]), color, C.BOLD)
                            for i, h in enumerate(headers))
    print(line)
    sep = "  " + "  ".join(c("─" * col_widths[i], color, C.DIM)
                           for i in range(n))
    print(sep)
    # Rows
    for row in rows:
        print("  " + "  ".join(str(row[i]).ljust(col_widths[i])
                               for i in range(n)))


# ============================================================
# SPINNER
# ============================================================
class Spinner:
    """Spinner đơn giản cho terminal."""
    FRAMES = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]

    def __init__(self, text: str = "Đang xử lý...", color: str = C.BRIGHT_CYAN):
        self.text = text
        self.color = color
        self._i = 0
        self._active = False

    def start(self):
        self._active = True
        self._tick()

    def _tick(self):
        if not self._active:
            return
        frame = self.FRAMES[self._i % len(self.FRAMES)]
        sys.stdout.write(f"\r  {c(frame, self.color)} {self.text}   ")
        sys.stdout.flush()
        self._i += 1

    def stop(self, final_text: str = None):
        self._active = False
        sys.stdout.write("\r" + " " * (len(self.text) + 20) + "\r")
        sys.stdout.flush()
        if final_text:
            print(f"  {final_text}")


# ============================================================
# CONFIRM / PROMPT
# ============================================================
def confirm(prompt: str, default: bool = True) -> bool:
    suffix = " [Y/n]" if default else " [y/N]"
    try:
        v = input(c(f"  ❓ {prompt}{suffix}: ", C.BRIGHT_YELLOW)).strip().lower()
    except (EOFError, KeyboardInterrupt):
        return default
    if not v:
        return default
    return v in ("y", "yes", "có", "ok", "1", "true")


def prompt(prompt_text: str, default: Optional[str] = None,
           validate=None) -> str:
    suffix = f" [{default}]" if default is not None else ""
    while True:
        try:
            v = input(c(f"  👉 {prompt_text}{suffix}: ", C.BRIGHT_GREEN)).strip()
        except (EOFError, KeyboardInterrupt):
            return default or ""
        if not v:
            return default or ""
        if validate is not None:
            try:
                if validate(v):
                    return v
            except Exception:
                pass
            error(f"Giá trị không hợp lệ: '{v}'")
            continue
        return v