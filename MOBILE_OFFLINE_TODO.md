# MOBILE_OFFLINE_TODO.md — Thống kê việc ĐÃ làm & CHƯA làm (v22.0)

## ✅ Việc ĐÃ làm

### 1. Giao diện Dark Studio Pro (Jetpack Compose Material 3 Dark)
- **`ui/Theme.kt`**: Bảng màu Material 3 Dark (`#0B0B0F`, `#15151C`, `#8B5CF6 → #6366F1`, `#22D3EE`, `#4ADE80`, `#FBBF24`, `#F87171`), Typography, Shapes.
- **`ui/components/StudioIcons.kt`**: Icon vẽ bằng code trên Compose `Canvas` (không phụ thuộc emoji).
- **`ui/components/TopBar.kt`**: TopBar mảnh `44dp`, nút gạt trạng thái `PTL`/`PY`, indicator `OFF` (Privacy), 3 icon nhỏ (`Mix`, `DNA`, `Studio Lab`).
- **`ui/components/ParamChips.kt`**: Hàng chip lọc `36dp`, bo `18dp`, viền gradient tím-cyan khi focus/mở menu.
- **`ui/components/PianoRollCanvas.kt`**: Thay thế `WebView` bằng native Compose `Canvas` — grid cao độ 10% opacity, grid nhịp mờ, màu theo track (melody tím, bass cyan, drum cam), glow note đang phát, animation shimmer khi sinh nhạc.
- **`ui/components/WaveformCard.kt` & `WaveformView.kt`**: Nâng cấp dual-layer waveform (`BlurMaskFilter` glow tím + core gradient cyan→tím→indigo), đường giữa `#1E1E28`, playhead.
- **`ui/components/CriticBar.kt`**: Card 1 dòng, 4 chip nhỏ, hiện `—` khi `score = 0`.
- **`ui/components/ActionButtons.kt`**: Lưới `2×2` (`SINH 8S` gradient tím-xanh, `BIẾN TẤU` viền tím, `KÉO DÀI`, `LƯU MIDI`), `56dp`, bo `20dp`, hiệu ứng nhấn co giãn & `CircularProgressIndicator`.
- **`ui/sheets/MixSheet.kt`**: `ModalBottomSheet` mixer 7 track với thanh trượt `VOL (CC7)` / `PAN (CC10)`.
- **`ui/sheets/DnaSheet.kt`**: `ModalBottomSheet` fingerprint, đồ thị contour `Canvas`, nút `Biến tấu theo DNA` & `Đảo ngược`.
- **`ui/sheets/StudioFeaturesSheet.kt`**: `ModalBottomSheet` cho OS Guard, Share, WorkManager & 16 tính năng Studio Lab.
- **`ui/StudioScreen.kt`**: Scaffold 1 màn hình 3 tầng kèm `SnackbarHost` tự ẩn 4s.

### 2. Sửa lỗi `score = 0` & Hỗ trợ `AI.ptl`
- **`MusicViewModel.kt`**: Sửa lỗi Chaquopy `PyObject.get("key")` (truy cập attribute thay vì dict key) sang `callAttr("get", key)` — sửa triệt để lỗi `score = 0`, `notes = 0`, `duration = 0`, và khoảng đen giữa màn hình.
- **`PtlModelBridge.kt`**: Hỗ trợ load `music_lite_int8.ptl` (PyTorch Mobile Lite) với sampling `temperature` + `top-k` + `repetition penalty` để giảm lặp giai điệu, kèm fallback an toàn về Python Engine thuần.
- **`app/build.gradle.kts`**: Bổ sung `kotlin-kapt`, `Room`, `WorkManager`, `pytorch_android_lite:1.13.1`.

### 3. Tính năng nâng cao cấp độ hệ điều hành (OS-level)
- **`os/DeviceGuard.kt`**: Đọc phần trăm pin & sạc qua `BatteryManager`, giám sát nhiệt độ `PowerManager.currentThermalStatus` (thermal throttle tự rút gọn độ dài sinh nhạc khi nóng/pin yếu).
- **`os/GenerationWorker.kt`**: `WorkManager` chạy nền sinh nhạc khi thiết bị đang sạc và pin không yếu.
- **`os/StudioDatabase.kt`**: Room SQLite native (`TrackEntity`, `TrackDao`, `StudioDatabase`).
- **`os/ShareHelper.kt` + `res/xml/file_paths.xml` + `AndroidManifest.xml`**: Android Share Intent qua `FileProvider` chia sẻ file `.mid`.

### 4. Hoàn thiện 16 ý tưởng phụ trong `studio_features.py` (thuần Python)
- `#1` Harmonic Intent, `#3` Emotional Arc, `#6` Counterpoint AI Module riêng, `#7` A/B Compare, `#10` Self-Improving Critic, `#11` Cloud-Job Offload (stub offline-safe), `#13` Vocal Guide Track, `#14` Cover Style Transfer, `#16` MIDI Diff, `#18` Learning Curve Dashboard PNG (encoder PNG thuần `zlib` + `struct`), `#19` Multi-User Profiles, `#20` Lyrics-Aware Melody, `#22` Loop & Stinger, `#23` Ambient Mode, `#24` Explain-Why Mode, `#25` Privacy Mode.
- Đã tích hợp wrappers trong `mobile_app_core.py` (`generate_quick_studio`, `extract_piano_roll_notes`, `ab_compare_tracks`, `diff_midi_tracks`, `export_learning_curve_png`, `explain_track_decisions`) và kiểm thử pass.

---

## ❌ Việc còn lại (cần chạy trên Android Studio / GitHub Actions)

1. **Compile & chạy thử APK thực tế trên máy Android**: Môi trường VM này không có Android SDK/NDK/Gradle — hãy push và chạy workflow `.github/workflows/build.yml` trên GitHub Actions để tải APK Debug và kiểm tra trên điện thoại thật.
2. **Đảm bảo `music_lite_int8.ptl` & `TimGM6mb.sf2` có trong `assets/` khi build**: Đã có bước tự tải trong `.github/workflows/build.yml`.
