"""
audio_qc.py - Kiểm tra kỹ thuật file âm thanh/MIDI xuất ra.

AudioQC cung cấp các phương thức thuần Python:
  * verify_midi(path) - kiểm tra file MIDI có hợp lệ, có nốt, có tempo.
  * estimate_duration(path) - ước tính độ dài (giây) từ file MIDI.
  * count_notes(path) - đếm tổng số nốt trên mọi track.
  * check_clipping / check_silence - dành cho file PCM (nếu có).
"""
from __future__ import annotations

from typing import Optional, Tuple

from .midi_io import read_midi, notes_from_midi, midi_info


class AudioQC:
    @staticmethod
    def verify_midi(path: str) -> Tuple[bool, Optional[str]]:
        """
        Kiểm tra file MIDI có đọc được và có nội dung nốt hợp lệ.
        Trả về (ok, reason).
        """
        try:
            md = read_midi(path)
            if md is None:
                return False, "file MIDI không đọc được hoặc không phải SMF"
            if md.n_notes == 0:
                return False, "không có nốt nào trong file"
            if md.length_sec <= 0:
                return False, "độ dài file = 0"
            return True, None
        except Exception as e:
            return False, f"lỗi đọc MIDI: {e}"

    @staticmethod
    def estimate_duration(path: str) -> float:
        """Ước tính độ dài (giây) từ file MIDI. Trả về 0 nếu lỗi."""
        try:
            dur, _ = midi_info(path)
            return dur
        except Exception:
            return 0.0

    @staticmethod
    def count_notes(path: str) -> int:
        """Đếm tổng số nốt trên mọi track. Trả về 0 nếu lỗi."""
        try:
            return len(notes_from_midi(path))
        except Exception:
            return 0

    @staticmethod
    def quick_report(path: str) -> str:
        """Trả về chuỗi mô tả ngắn gọn về file MIDI (dùng in terminal)."""
        ok, reason = AudioQC.verify_midi(path)
        if not ok:
            return f"❌ {path}: {reason}"
        try:
            dur, n = midi_info(path)
            return (f"✅ {path}: {n} nốt, {dur:.1f}s")
        except Exception:
            return f"✅ {path}: (đọc được nhưng không lấy được thông tin chi tiết)"
