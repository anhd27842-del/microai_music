"""MP3Converter - MIDI → MP3 với fluidsynth + ffmpeg."""
import os
import subprocess
from pathlib import Path


class MP3Converter:
    # Thư mục hệ thống mặc định
    SOUNDFONT_CANDIDATES = [
        "/usr/share/sounds/sf2/FluidR3_GM.sf2",
        "/usr/share/soundfonts/default.sf2",
        "/usr/share/sounds/sf2/default-GM.sf2",
        "/usr/share/soundfonts/FluidR3_GM.sf2",
    ]

    @classmethod
    def _project_roots(cls):
        """Các thư mục có thể chứa soundfont trong project."""
        here = Path(__file__).resolve()
        # music_engine/mp3_converter.py → parent.parent = project root
        project_root = here.parent.parent
        return [
            project_root / "soundfonts",
            project_root / "soundfont",
            project_root / "sf2",
            project_root,  # ngay cạnh run.py
            Path.cwd() / "soundfonts",
            Path.cwd(),
        ]

    @classmethod
    def find_soundfont(cls, explicit: str = None):
        # 1. Đường dẫn truyền tay
        if explicit and os.path.exists(explicit):
            return explicit

        # 2. Thư mục chuẩn Linux
        for c in cls.SOUNDFONT_CANDIDATES:
            if os.path.exists(c):
                return c

        # 3. Thư mục trong project (soundfonts/ cạnh run.py)
        for root in cls._project_roots():
            if not root.exists():
                continue
            for f in sorted(root.glob("*.sf2")):
                return str(f)
            for f in sorted(root.glob("**/*.sf2")):
                return str(f)

        # 4. Quét rộng trong home (chậm hơn, để cuối)
        home = Path.home()
        if home.exists():
            for r, _, files in os.walk(str(home)):
                for f in files:
                    if f.lower().endswith(".sf2"):
                        return os.path.join(r, f)

        return None

    @classmethod
    def convert(cls, midi_path: str, mp3_path: str, soundfont: str = None,
                bitrate: str = "192k"):
        sf = cls.find_soundfont(soundfont)
        if sf is None:
            print("  ⚠️ Không tìm thấy soundfont .sf2")
            print("     → Đặt file .sf2 vào thư mục ./soundfonts/ cạnh run.py")
            print("     → Hoặc dùng: --soundfont /duong/dan/file.sf2")
            return False

        print(f"  🎵 Soundfont: {sf}")
        wav_path = str(mp3_path).replace(".mp3", ".wav")

        try:
            subprocess.run(
                ["fluidsynth", "-ni", "-g", "0.8", "-F", wav_path, sf, midi_path],
                check=True, capture_output=True, timeout=180)
        except (subprocess.CalledProcessError, FileNotFoundError,
                subprocess.TimeoutExpired) as e:
            print(f"  ⚠️ fluidsynth lỗi: {e}")
            return False

        try:
            subprocess.run(
                ["ffmpeg", "-y", "-i", wav_path, "-codec:a", "libmp3lame",
                 "-b:a", bitrate, mp3_path],
                check=True, capture_output=True, timeout=180)
            try:
                os.remove(wav_path)
            except Exception:
                pass
            return True
        except (subprocess.CalledProcessError, FileNotFoundError) as e:
            print(f"  ⚠️ ffmpeg lỗi: {e}")
            return False