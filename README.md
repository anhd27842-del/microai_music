# microai_music (Android Offline Studio · v21.0)

Cấu trúc dự án **Android Chaquopy + Jetpack Compose + NDK/CMake** cho AI Music Studio chạy offline 1 màn hình:

```text
.
├── settings.gradle.kts                  # Khai báo Chaquopy Maven repo
├── build.gradle.kts                     # Android / Kotlin Compose / Chaquopy plugins
├── gradle/wrapper/gradle-wrapper.properties
├── .github/workflows/build.yml          # GitHub Actions build Debug APK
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
        ├── assets/                      # (Tuỳ chọn) TimGM6mb.sf2 nhúng sẵn; model ONNX tải trong app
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
## Tài nguyên AI & âm thanh

- Model ONNX (`music_int8_balanced.onnx`) và SoundFont (`TimGM6mb.sf2`) được quản lý trong app tại **Trạm tài nguyên 📦**.
- File lưu ngoài cùng bộ nhớ công khai: `/storage/emulated/0/music_model/models/` và `/storage/emulated/0/music_model/soundfonts/` (không dùng `Android/data` hay `filesDir`).
- Android 11+ dùng quyền `MANAGE_EXTERNAL_STORAGE`; Android 6–10 dùng `WRITE_EXTERNAL_STORAGE` runtime + `requestLegacyExternalStorage`.
- Trước khi nghe/xuất WAV, cần có `tsf.h` + `tml.h` trong `app/src/main/cpp/` (CI/tarball đầy đủ đã kèm).