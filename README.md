# microai_music (Android Offline Studio · v21.0)

Cấu trúc dự án **Android Chaquopy + Jetpack Compose + NDK/CMake** cho AI Music Studio chạy offline 1 màn hình:

```text
.
├── settings.gradle.kts                  # Khai báo Chaquopy Maven repo
├── build.gradle.kts                     # Android / Kotlin Compose / Chaquopy plugins
├── gradle/wrapper/gradle-wrapper.properties
├── .github/workflows/build-apk.yml      # GitHub Actions build Debug APK
├── scripts/export_onnx_mobile.py        # Export & quantize .pt -> .onnx -> int8
├── MOBILE_OFFLINE_TODO.md               # Thống kê việc đã làm & việc chưa làm
└── app/
    ├── build.gradle.kts                 # Chaquopy + Compose + NDK + CMake
    └── src/main/
        ├── AndroidManifest.xml
        ├── python/                      # Chaquopy tự thêm vào sys.path
        │   ├── microai_music.py
        │   ├── run.py
        │   └── music_engine/            # Toàn bộ engine v21.0 (thuần Python)
        ├── assets/                      # Đặt TimGM6mb.sf2 & music_lite_int8.ptl
        ├── cpp/                         # CMakeLists.txt + tsf_impl.cpp (TinySoundFont JNI)
        ├── java/com/microai/musicstudio/
        │   ├── MainActivity.kt          # UI 1 màn hình Jetpack Compose
        │   ├── MusicViewModel.kt        # State + gọi Python Chaquopy
        │   ├── MidiPlayer.kt            # JNI TinySoundFont + AudioTrack
        │   ├── WaveformView.kt          # Custom View vẽ waveform từ PCM
        │   └── PianoRollWebView.kt      # WebView hiển thị SVG piano roll
        └── res/values/strings.xml
```

## Chạy thử lõi Python trên PC / Termux

```bash
PYTHONPATH=app/src/main/python python3 app/src/main/python/run.py --fallback --idea "nhạc buồn piano 80bpm"
```

## Build Debug APK trên GitHub Actions

Mở tab **Actions** trên GitHub → chạy workflow **Build Android Debug APK** → tải artifact `microai-music-debug-apk`.
(Trước khi nghe âm thanh thật trên điện thoại, hãy thêm `tsf.h` + `tml.h` vào `app/src/main/cpp/` và `TimGM6mb.sf2` vào `app/src/main/assets/`.)