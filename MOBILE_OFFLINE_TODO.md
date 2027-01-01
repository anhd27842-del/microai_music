# MOBILE_OFFLINE_TODO.md — Thống kê việc ĐÃ làm & CHƯA làm

## ✅ Việc ĐÃ làm & đồng bộ lên GitHub

### 1. Tái cấu trúc repo chuẩn Android Chaquopy
- Đã di chuyển toàn bộ `music_engine/`, `microai_music.py`, `run.py` vào **`app/src/main/python/`** (để Chaquopy tự thêm vào `sys.path`, Kotlin gọi `py.getModule("music_engine.mobile_app_core")` hoạt động đúng).
- Đã cập nhật `scripts/export_onnx_mobile.py` trỏ tới `app/src/main/python/`.
- Đã kiểm tra không có file rỗng thừa trong repo.

### 2. Khung build Android Gradle + GitHub Actions
- `settings.gradle.kts` (khai báo repo `https://chaquo.com/maven`).
- `build.gradle.kts` (plugin AGP 8.5.2, Kotlin Compose 2.0.20, Chaquopy 15.0.1).
- `gradle/wrapper/gradle-wrapper.properties` (Gradle 8.7).
- `app/build.gradle.kts` (Chaquopy Python 3.11, Jetpack Compose, `abiFilters = arm64-v8a / armeabi-v7a`, `externalNativeBuild` CMake).
- `app/src/main/AndroidManifest.xml`, `app/src/main/res/values/strings.xml`, `app/src/main/assets/README.md`.
- `.github/workflows/build-apk.yml` (workflow build Debug APK trên GitHub Actions).

### 3. UI 1 màn hình Jetpack Compose & cầu nối Kotlin ↔ Python ↔ C++
- `app/src/main/java/com/microai/musicstudio/MainActivity.kt` — `MusicStudioScreen` 1 màn hình dùng 1 tay: 5 dropdown (`Mood`, `Key`, `BPM`, `Inst`, `Groove`), `WaveformView`, `PianoRollWebView`, 3 nút chính (`Sinh 8s`, `Biến tấu`, `Kéo dài`), 3 nút phụ (`Lưu`, `Mix`, `DNA`), điểm Critic Score và báo lỗi.
- `app/src/main/java/com/microai/musicstudio/MusicViewModel.kt` — gọi các hàm Python `generate_quick`, `vary_track`, `extend_track`, `get_mix_summary`, `get_motif_dna_summary`.
- `app/src/main/java/com/microai/musicstudio/MidiPlayer.kt` — gọi JNI `nativeRenderMidiToPcm()` + phát `AudioTrack`, kèm `sf2Path()` copy `TimGM6mb.sf2` từ `assets/` ra `filesDir`.
- `app/src/main/java/com/microai/musicstudio/WaveformView.kt` — vẽ waveform từ PCM `ShortArray` (nhẹ, không cần WAV).
- `app/src/main/java/com/microai/musicstudio/PianoRollWebView.kt` — hiển thị file HTML/SVG piano roll offline.
- `app/src/main/cpp/CMakeLists.txt` & `tsf_impl.cpp` — cầu nối JNI TinySoundFont có guard `#if __has_include("tsf.h")` (không crash khi chưa chép `tsf.h`).

### 4. Python Engine v21.0 & Wrappers cho Kotlin
- `app/src/main/python/music_engine/mobile_app_core.py` — bổ sung đầy đủ wrapper cấp module: `generate_quick()`, `vary_track()`, `extend_track()`, `get_dropdown_options()`, `get_mix_summary()`, `get_motif_dna_summary()`.
- Đã có sẵn & kiểm thử pass: `MotifDNA` (`motif_dna.py`), `GrooveLibrary` (`groove_library.py` — 16 groove), `MixAssistant` (`mix_assistant.py`), `PromptLibrary` + `TrackLibrary` + `SnapshotStore` (`mobile_storage.py`), `render_piano_roll_svg()`, `detect_safe_mode()`.
- Đã sửa lỗi cũ trong `motif_engine.py`, `self_critic.py`, `pipeline.py`, `structure_engine.py`, `microai_music.py` (import an toàn không cần `torch`).

---

## ❌ Việc CHƯA làm (cần hoàn thiện thêm trên PC / Colab / Android Studio)

1. **Chưa có file nhị phân `TimGM6mb.sf2` (~6MB) trong `app/src/main/assets/`**
   - Cần tải SoundFont hợp lệ về đặt vào `app/src/main/assets/TimGM6mb.sf2` (kiểm tra license trước khi phát hành).
2. **Chưa có file `music_lite_int8.ptl` (~334MB) / checkpoint `.pt` gốc**
   - Môi trường này không có file checkpoint gốc, `torch`, `onnx`, `onnxruntime`, GPU.
   - Khi có `.pt`, chạy `scripts/export_onnx_mobile.py` trên PC/Colab; khi phát hành Play Store nên dùng **Play Asset Delivery** để vượt giới hạn 150MB.
3. **Chưa có `tsf.h` & `tml.h` (TinySoundFont + TinyMidiLoader) đầy đủ trong `app/src/main/cpp/`**
   - Hiện `tsf_impl.cpp` chỉ là stub an toàn (guard `#if __has_include("tsf.h")`) để build không lỗi. Cần thêm `tsf.h` + `tml.h` và nối vòng lặp parse MIDI event → `tsf_note_on`/`tsf_note_off` → `tsf_render_short` để phát đúng giai điệu MIDI.
4. **Chưa compile & chạy thử APK thực tế trên máy Android**
   - Môi trường VM này không có Android SDK/NDK, Gradle, JDK Android, hay thiết bị thật. Hãy chạy workflow `.github/workflows/build-apk.yml` trên GitHub Actions hoặc mở bằng Android Studio để compile/fix cảnh báo Gradle (nếu có) và test trên điện thoại.
5. **Chưa tạo file `gradlew` / `gradle-wrapper.jar` nhị phân**
   - GitHub Actions workflow đã dùng `gradle/actions/setup-gradle@v4` (Gradle 8.7) nên không phụ thuộc `gradlew`. Nếu build local bằng Android Studio, IDE sẽ tự sync hoặc chạy `gradle wrapper`.
6. **Chưa triển khai các tính năng OS-level nâng cao**
   - Thermal throttle, đọc phần trăm pin qua `BatteryManager`, `WorkManager` chạy nền khi sạc, Room SQLite native, Android Share Intent (hiện `saveToDownloads()` copy trực tiếp sang thư mục Download — với Android 10+ nên nâng cấp sang `MediaStore`).
7. **Các ý tưởng phụ chưa triển khai trong danh sách 25 ý tưởng ban đầu**
   - `#1` Harmonic Intent, `#3` Emotional Arc, `#6` Counterpoint AI module riêng, `#7` A/B Compare, `#10` Self-Improving Critic, `#11` Cloud-Job Offload, `#13` Vocal Guide Track, `#14` Cover Style Transfer, `#16` MIDI Diff, `#18` Learning Curve Dashboard PNG, `#19` Multi-User Profiles, `#20` Lyrics-Aware Melody, `#22` Loop & Stinger, `#23` Ambient Mode, `#24` Explain-Why Mode, `#25` Privacy Mode.
