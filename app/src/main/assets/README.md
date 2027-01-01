# Assets Directory (v23 Thin APK)

**Từ v23, APK chủ đích giữ NHẸ (~20MB).** Chỉ nên đặt vào đây:

- `TimGM6mb.sf2` (~6 MB) — SoundFont GM để máy nghe được ngay lần đầu
  (GitHub Actions tự tải bằng link `resolve/main/`). `MidiPlayer.kt`/`AssetRegistry.kt`
  sẽ copy ra `filesDir` khi cần.

KHÔNG nhúng model vào assets nữa:

- `music_int8_balanced.onnx` (~321MB) → người dùng tải trong app ở **📦 Trạm tài nguyên**,
  lưu vào `/storage/emulated/0/music_model/models/` (qua SAF — gỡ app không mất file).
- Bản `.ptl` cũ vẫn được `PtlModelBridge` nhận nếu người dùng tự chép vào
  `music_model/models/` (không còn lib PyTorch Lite trong APK nhẹ — khi đó chế độ PTL báo rõ).

> Nếu build bản nội bộ kèm model: chạy workflow "HeHe Thin APK" với checkbox
> `embed_model` — APK >350MB, chỉ sideload, không lên Play Store (dùng Play Asset Delivery khi phát hành).
