# MOBILE_OFFLINE_TODO.md — Danh sách các hạng mục chưa thể hoàn thành trong môi trường này

Tài liệu này liệt kê **minh bạch, cụ thể** các phần trong lộ trình **Android App Offline (11 mục)** đã hoàn thành trong repo và các phần **chưa thể thực hiện trực tiếp tại đây** do giới hạn môi trường (không có Android SDK/NDK, Flutter, Rust toolchain, GPU, checkpoint `.pt` gốc, `torch`/`onnx`/`onnxruntime`, TinySoundFont C/C++ và thiết bị Android thật).

---

## ✅ Đã hoàn thành & đẩy lên GitHub (v21.0)

| Hạng mục | File | Ghi chú |
| :--- | :--- | :--- |
| **Motif DNA (#4)** | `music_engine/motif_dna.py` | Trích xuất DNA 4–8 nốt, 10+ kiểu biến tấu, đối chiếu `MotifMemoryStore` (thuần Python). |
| **Groove Template Library (#5)** | `music_engine/groove_library.py` | 16 template nhịp điệu (pop, trap, bossa, swing, shuffle, half-time, waltz 3/4, lofi, rock, EDM, reggae, funk, afrobeat, latin...). |
| **Mix Assistant (#8)** | `music_engine/mix_assistant.py` | Cân velocity, thêm CC7 (Volume), CC10 (Pan), fade-in/fade-out tự động. |
| **Cập nhật Arranger + Transition Polish (#9)** | `music_engine/arranger.py` | Tích hợp `GrooveLibrary`, `MotifDNA`, `MixAssistant`, thêm pickup note trước `chorus`/`drop`/`bridge`. |
| **Local SQLite Storage (Mục 7)** | `music_engine/mobile_storage.py` | `PromptLibrary` (#15), `TrackLibrary` với Auto Tagging & Search (#21), `SnapshotStore` (#17). |
| **Mobile 1-process Orchestrator (Mục 1, 4, 5, 8)** | `music_engine/mobile_app_core.py` | `MobileAppCore` (`generate_quick` 8s, `extend_track`, `vary_track`), `render_piano_roll_svg()` siêu nhẹ không cần PIL/matplotlib, `detect_safe_mode()` đọc `/proc/meminfo`. |
| **Script Export & Quantize ONNX (Mục 3, GĐ 1)** | `scripts/export_onnx_mobile.py` | Sẵn sàng convert `.pt` → `.onnx` (opset 17) → dynamic `int8` trên PC/Colab. |
| **Sửa lỗi code khi soi repo** | `motif_engine.py`, `self_critic.py`, `pipeline.py`, `structure_engine.py`, `microai_music.py` | Sửa lỗi `sequence` luôn dịch 0, crash `NameError: nn` khi thiếu `torch`, dead code trong `pipeline.py`, `start_bar` hardcode `4.0`. |

---

## ❌ Các hạng mục CHƯA thể làm trong môi trường hiện tại

### 1. Chuyển đổi & lượng tử hoá thực tế model 250M params (Mục 3, GĐ 1)
- **Không thể làm được vì:**
  - Repo hiện **không chứa file checkpoint `.pt`** của model `MicroMusic` (~250M params).
  - Môi trường này không cài `torch`, `onnx`, `onnxruntime` và không có GPU để chạy INT4 / QAT (Quantization-Aware Training).
- **Cần làm tiếp (trên Google Colab / PC có GPU):**
  1. Cài: `pip install torch onnx onnxruntime`
  2. Chạy script đã tạo sẵn:
     ```bash
     python3 scripts/export_onnx_mobile.py --ckpt /path/to/model_v8.pt --out-dir ./mobile_models --seq-len 256
     ```
  3. Kiểm tra kích thước file `*_int8.onnx` và sai số logits so với fp32 trước khi đóng gói vào app.
  4. (Tùy chọn) Nếu muốn ~120MB (INT4/QAT) hoặc `llama.cpp` GGUF (`Q4_K_M`), cần viết converter kiến trúc `MicroMusic` → GGUF hoặc dùng ExecuTorch trên PyTorch 2.x.

### 2. Đóng gói Android APK (Mục 1, 2, 9 — GĐ 3 & GĐ 4)
- **Không thể làm được vì:**
  - Không có **Android SDK / NDK / Gradle / JDK Android**, **Flutter / Dart SDK**, **Buildozer/Kivy** hoặc license **Chaquopy** để compile và ký APK.
- **Cần làm tiếp:**
  - **Giai đoạn thử nghiệm nhanh (Chaquopy hoặc Kivy/Buildozer):**
    - Đưa thư mục `music_engine/` (đã chạy thuần Python) vào project Android studio với Chaquopy hoặc `buildozer.spec`.
    - Kết nối nút bấm UI tới `MobileAppCore.generate_quick()`, `extend_track()`, `vary_track()`.
  - **Giai đoạn chính thức (Flutter / Jetpack Compose + Rust core):**
    - Port `theory.py`, `groove_library.py`, `motif_dna.py`, `mix_assistant.py`, `arranger.py`, `midi_io.py` sang Rust (`cargo`), gọi qua `flutter_rust_bridge` hoặc JNI.
    - Tích hợp `onnxruntime-mobile` (Android AAR) để chạy file `*_int8.onnx` trực tiếp.

### 3. Tầng Âm Thanh Offline: TinySoundFont + AAudio / AudioTrack (Mục 6, GĐ 5)
- **Không thể làm được vì:**
  - Chưa có file source C/C++ **TinySoundFont** (`tsf.h`), chưa có file soundfont nhỏ (`.sf2` 2–5MB), và không có Android NDK để biên dịch AAudio/AudioTrack.
  - Cần người phát hành tự kiểm tra **license của soundfont** (ví dụ `FluidR3_GM_gs.sf2` / GPL / MIT) trước khi đưa lên Google Play.
- **Cần làm tiếp:**
  - Tải `tsf.h` (TinySoundFont, MIT license) + soundfont cắt gọn hợp lệ (2–5MB) vào `android/app/src/main/cpp/` và `assets/`.
  - Viết hàm JNI/C++ render MIDI → PCM 16-bit → phát qua `AAudio` hoặc `AudioTrack`.
  - Hỗ trợ xuất file `.mid` và `.wav` (không cần `fluidsynth`/`ffmpeg`).

### 4. UI/UX Mobile Native 1 Màn Hình (Mục 5)
- **Đã có sẵn lõi dữ liệu & SVG piano roll** trong `music_engine/mobile_app_core.py`, nhưng **chưa có project Jetpack Compose / Flutter** thực thụ vì thiếu SDK để build/preview thiết bị Android.
- **Cần làm tiếp:**
  - Xây màn hình 1 trang gồm dropdown Mood / Key / BPM / Instrument / Groove, thanh Waveform/Playback, nút `Sinh 8s` / `Biến tấu` / `Kéo dài` / `Lưu`, hiển thị file `.svg` từ `render_piano_roll_svg()` qua WebView hoặc widget canvas native.

### 5. Tính năng OS-level trên Android (Mục 7, 8, 10)
- **Không thể test/build trong Linux VM không có Android runtime:**
  - **Thermal throttling:** đọc nhiệt độ CPU Android (`/sys/class/thermal/...` hoặc `PowerManager.getCurrentThermalStatus()` API 29+) để giảm số thread inference khi nóng máy.
  - **Battery check:** đọc phần trăm pin qua `BatteryManager` để tự bật Safe Mode khi pin < 20% (hiện `detect_safe_mode()` mới kiểm tra được RAM qua `/proc/meminfo`).
  - **Background inference:** dùng Android `WorkManager` để sinh nhạc dài khi cắm sạc.
  - **Native Storage / Share Intent / Room SQLite:** ánh xạ schema từ `music_engine/mobile_storage.py` sang Room nếu chuyển hẳn sang Kotlin, lưu tại `/Android/data/<pkg>/files/`, export qua Android Share Intent.
  - **Giới hạn APK 150MB của Google Play:** cấu hình **Android App Bundle (AAB)** với Play Asset Delivery / Dynamic Feature Module hoặc tải model `*_int8.onnx` ở lần mở app đầu tiên.

### 6. Các ý tưởng phụ chưa triển khai trong đợt này (từ danh sách 25 ý tưởng ban đầu)
- Chưa làm (để ưu tiên đúng các mục cốt lõi v21.0 + Offline Mobile):
  - `#1` Harmonic Intent tension curve (logits bias)
  - `#3` Emotional Arc Engine toàn bài
  - `#6` Counterpoint AI module riêng (hiện `MelodyShaper` + `MotifDNA` đảm nhiệm)
  - `#7` A/B Compare Engine
  - `#10` Self-Improving Critic (học trọng số từ SQLite)
  - `#11` Cloud-Job Offload qua Colab/Drive
  - `#13` Vocal Guide Track riêng
  - `#14` Cover Style Transfer
  - `#16` MIDI Diff
  - `#18` Learning Curve Dashboard (PNG)
  - `#19` Multi-User Profiles
  - `#20` Lyrics-Aware Melody (tiếng Việt)
  - `#22` Loop & Stinger Generator
  - `#23` Ambient / Meditation Mode
  - `#24` Explain-Why Mode
  - `#25` Privacy Mode
