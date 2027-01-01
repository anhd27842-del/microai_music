# Assets Directory (Offline Model & SoundFont)

Đặt 2 file nhị phân lớn vào thư mục này trước khi build APK:

- `TimGM6mb.sf2` (~6 MB) — SoundFont GM cho TinySoundFont (`MidiPlayer.kt` sẽ copy ra `context.filesDir` ở lần chạy đầu).
- `music_lite_int8.ptl` (~334 MB, tùy chọn) — Model đã lượng tử hoá (khi phát hành Play Store nên dùng **Play Asset Delivery** vì vượt giới hạn 150 MB của APK).

> **Lưu ý:** Không commit file nhị phân hàng trăm MB trực tiếp lên Git thường; hãy dùng Git LFS hoặc tải trong bước CI GitHub Actions.
