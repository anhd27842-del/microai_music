"""CoCreationSession - menu đồng sáng tác tương tác."""
from .constants import INSTRUMENTS, KEY_ROOTS


class CoCreationSession:
    GENRE_OPTIONS = ["EDM / Electronic", "Ballad", "Classical", "Jazz", "Pop", "Rock"]
    EMOTION_OPTIONS = ["uplifting", "melancholic", "peaceful", "tense / heroic", "neutral"]
    INST_OPTIONS = list(INSTRUMENTS.keys())
    KEY_OPTIONS = list(KEY_ROOTS.keys())

    def __init__(self, plan, spec, corrector):
        self.plan = plan
        self.spec = spec
        self.corrector = corrector

    def show_plan(self):
        print("\n" + "=" * 66)
        print("🤝 ĐỒNG SÁNG TÁC - KẾ HOẠCH NHÁP (BẠN CÓ THỂ SỬA)")
        print("=" * 66)
        print(f"  [1] Thể loại        : {self.plan.genre}")
        print(f"  [2] Cảm xúc         : {self.plan.core_emotion}")
        print(f"  [3] Nhạc cụ         : {self.plan.instrument_choice}")
        print(f"  [4] BPM             : {self.plan.target_bpm}")
        print(f"  [5] Tông / Thang âm : {self.plan.key_choice} ({self.plan.scale_choice})")
        print(f"  [6] Cấu trúc        : {' → '.join(f'{n}({r*100:.0f}%)' for n, r in self.plan.structure_plan)}")
        print(f"  [7] Độ dài (giây)   : {self.spec.duration_sec:.1f}")
        print(f"  [8] Nhiệt độ        : {self.spec.temperature:.2f}")
        print(f"  [9] Hình phạt lặp   : {self.spec.rep_penalty:.2f}")
        print("=" * 66)

    def edit_field(self, idx):
        try:
            if idx == "1":
                print(f"  Lựa chọn: {', '.join(self.GENRE_OPTIONS)}")
                v = input("  Nhập thể loại: ").strip()
                for g in self.GENRE_OPTIONS:
                    if v.lower() in g.lower():
                        self.plan.genre = g
                        print(f"  ✅ {g}")
                        return
            elif idx == "2":
                print(f"  Lựa chọn: {', '.join(self.EMOTION_OPTIONS)}")
                v = input("  Nhập cảm xúc: ").strip().lower()
                for e in self.EMOTION_OPTIONS:
                    if v in e.lower():
                        self.plan.core_emotion = e
                        print(f"  ✅ {e}")
                        return
            elif idx == "3":
                print(f"  Lựa chọn: {', '.join(self.INST_OPTIONS)}")
                v = input("  Nhập nhạc cụ: ").strip().lower()
                if v in INSTRUMENTS:
                    self.plan.instrument_choice = v
                    self.spec.instrument = v
                    print(f"  ✅ {v}")
            elif idx == "4":
                try:
                    bpm = int(input("  BPM (60-200): ").strip())
                    if 60 <= bpm <= 200:
                        self.plan.target_bpm = bpm
                        self.spec.bpm = bpm
                        print(f"  ✅ {bpm}")
                except ValueError:
                    pass
            elif idx == "5":
                print(f"  Lựa chọn: {', '.join(self.KEY_OPTIONS)}")
                v = input("  Nhập tông: ").strip()
                if v in KEY_ROOTS:
                    self.plan.key_choice = v
                    self.spec.key = v
                    self.spec.root_pitch = KEY_ROOTS[v]
                    self.plan.scale_choice = "minor" if v.endswith("m") else "major"
                    print(f"  ✅ {v}")
            elif idx == "6":
                v = input("  Cấu trúc (vd: intro:10,verse:30,chorus:40,outro:20): ").strip()
                try:
                    parts = [p.strip().split(":") for p in v.split(",") if ":" in p]
                    ns = [(n.strip().lower(), float(r) / 100.0) for n, r in parts]
                    if abs(sum(r for _, r in ns) - 1.0) <= 0.05:
                        self.plan.structure_plan = ns
                        self.spec.sections = ns
                        print(f"  ✅ {len(ns)} section")
                except Exception:
                    pass
            elif idx == "7":
                try:
                    dur = float(input("  Độ dài (10-180s): ").strip())
                    if 10 <= dur <= 180:
                        self.spec.duration_sec = dur
                        print(f"  ✅ {dur}s")
                except ValueError:
                    pass
            elif idx == "8":
                try:
                    t = float(input("  Temperature (0.5-1.4): ").strip())
                    if 0.5 <= t <= 1.4:
                        self.spec.temperature = t
                        print(f"  ✅ {t:.2f}")
                except ValueError:
                    pass
            elif idx == "9":
                try:
                    r = float(input("  Rep penalty (1.05-1.60): ").strip())
                    if 1.05 <= r <= 1.60:
                        self.spec.rep_penalty = r
                        print(f"  ✅ {r:.2f}")
                except ValueError:
                    pass
        except (EOFError, KeyboardInterrupt):
            print("  ⚠️ Không có input, giữ nguyên giá trị cũ.")

    def run(self):
        self.show_plan()
        while True:
            try:
                cmd = input(
                    "\n👉 [Enter]=Chốt | [1-9]=Sửa | [r]=Lý do | [h]=Xem lại | [q]=Huỷ: "
                ).strip().lower()
            except (EOFError, KeyboardInterrupt):
                print("\n✅ Đã chốt (không có input).")
                return True
            if cmd == "" or cmd in ("ok", "y"):
                print("✅ Đã chốt!")
                return True
            elif cmd == "q":
                print("❌ Đã huỷ.")
                return False
            elif cmd == "h":
                self.show_plan()
            elif cmd == "r":
                print("\n🧩 Lý do:")
                for r in self.plan.reasoning:
                    print(f"   • {r}")
            elif cmd in [str(i) for i in range(1, 10)]:
                self.edit_field(cmd)
                self.show_plan()
            else:
                print("⚠️ Lệnh không hợp lệ.")