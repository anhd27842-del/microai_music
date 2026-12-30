"""Nhạc lý + hằng số."""

SCALES = {
    "major": [0, 2, 4, 5, 7, 9, 11], "minor": [0, 2, 3, 5, 7, 8, 10],
    "harmonic_minor": [0, 2, 3, 5, 7, 8, 11], "dorian": [0, 2, 3, 5, 7, 9, 10],
    "phrygian": [0, 1, 3, 5, 7, 8, 10], "lydian": [0, 2, 4, 6, 7, 9, 11],
    "mixolydian": [0, 2, 4, 5, 7, 9, 10],
}
PROGRESSIONS = {
    "uplifting": [[0,4,7], [5,9,12], [7,11,14], [5,9,12]],
    "sad": [[0,3,7], [5,8,12], [3,7,10], [7,10,14]],
    "epic": [[0,4,7], [7,11,14], [5,9,12], [0,4,7]],
    "dark": [[0,3,7], [1,5,8], [0,3,7], [8,12,15]],
    "jazz": [[0,3,7,10], [5,8,12,15], [2,5,9,12], [7,10,14,17]],
    "blues": [[0,4,7,10], [0,4,7,10], [5,9,12,15], [7,11,14,17]],
    "edm": [[0,3,7], [8,12,15], [5,8,12], [7,10,14]],
    "classical": [[0,4,7], [5,9,12], [7,11,14], [0,4,7]],
}
SECTION_PROGRESSIONS = {**PROGRESSIONS}
DYNAMIC_ARC = {
    "intro": 0.40, "verse": 0.55, "build": 0.70, "chorus": 0.85,
    "drop": 1.00, "break": 0.45, "bridge": 0.60, "theme": 0.60,
    "variation": 0.75, "coda": 0.55, "outro": 0.30,
}
SECTION_LAYERS = {
    "intro": {"arp": False, "counter": False, "drums": False, "pad": True, "fill": False},
    "verse": {"arp": False, "counter": False, "drums": True, "pad": True, "fill": False},
    "build": {"arp": True, "counter": False, "drums": True, "pad": True, "fill": False},
    "chorus": {"arp": True, "counter": True, "drums": True, "pad": True, "fill": True},
    "drop": {"arp": True, "counter": True, "drums": True, "pad": True, "fill": True},
    "break": {"arp": False, "counter": False, "drums": False, "pad": True, "fill": False},
    "bridge": {"arp": False, "counter": True, "drums": True, "pad": True, "fill": False},
    "theme": {"arp": False, "counter": False, "drums": True, "pad": True, "fill": False},
    "variation": {"arp": True, "counter": True, "drums": True, "pad": True, "fill": True},
    "coda": {"arp": False, "counter": False, "drums": True, "pad": True, "fill": False},
    "outro": {"arp": False, "counter": False, "drums": False, "pad": True, "fill": False},
}
INSTRUMENTS = {"piano": 0, "epiano": 4, "strings": 48, "synth": 80,
               "pad": 88, "guitar": 24, "bass": 32, "organ": 16}
KEY_ROOTS = {"C": 60, "G": 67, "D": 62, "A": 69, "E": 64,
             "Am": 69, "Em": 64, "Dm": 62, "Bm": 71, "F": 65}
NAME_POOL = ["Aria","Lyra","Nyx","Sora","Kai","Luna","Orion","Vega",
             "Zephyr","Echo","Nova","Rune","Iris","Aeon","Sage","Riven",
             "Cinder","Dusk","Fable","Gale","Halo","Isla","Jade","Kite",
             "Lumen","Mist","Opal","Pulse","Quill","Reverie","Solace","Wren"]
PERSONALITY_TAGS = ["năng động","trầm lắng","bùng nổ","mơ màng","kiên định",
                    "bí ẩn","tươi sáng","u buồn","hoang dã","thanh lịch",
                    "nhiệt huyết","tĩnh tại","phiêu lưu","cô đơn","hân hoan"]
FALLBACK_SPELL = {
    "thư gián":"thư giãn","sôi đọng":"sôi động","lãng mạng":"lãng mạn",
    "cổ điẻn":"cổ điển","nhạc buồnn":"nhạc buồn","nhạc vuii":"nhạc vui",
    "chill lắmm":"chill lắm","nhẹ nhàngg":"nhẹ nhàng","kịch tínhh":"kịch tính",
    "dồn dậpp":"dồn dập","hào hùngg":"hào hùng","bi trángg":"bi tráng",
    "tình cảmm":"tình cảm","vui tươii":"vui tươi","huyền bíi":"huyền bí",
    "ma mịi":"ma mị",
}

# ---------------------------------------------------------------------------
# Hằng số bổ sung cho hệ thống 18.0 (các module mới import)
# ---------------------------------------------------------------------------

# Cấu trúc bề textures theo section: comp mode, arp, pad, drums
SECTION_TEXTURE = {
    "intro":    {"comp": "sustain", "arp": False, "pad": True,  "drums": False},
    "verse":    {"comp": "sustain", "arp": False, "pad": True,  "drums": True},
    "build":    {"comp": "pulse",   "arp": True,  "pad": True,  "drums": True},
    "chorus":   {"comp": "stab",    "arp": True,  "pad": True,  "drums": True},
    "drop":     {"comp": "stab",    "arp": True,  "pad": True,  "drums": True},
    "break":    {"comp": "sustain", "arp": False, "pad": True,  "drums": False},
    "bridge":   {"comp": "pulse",   "arp": False, "pad": True,  "drums": True},
    "theme":    {"comp": "sustain", "arp": False, "pad": True,  "drums": True},
    "variation":{"comp": "stab",    "arp": True,  "pad": True,  "drums": True},
    "coda":     {"comp": "sustain", "arp": False, "pad": True,  "drums": True},
    "outro":    {"comp": "sustain", "arp": False, "pad": True,  "drums": False},
}

# GM percussion map (channel 9)
GM_DRUMS = {
    "kick": 36, "snare": 38, "hat_closed": 42, "hat_open": 46,
    "ride": 51, "crash": 49, "tom_mid": 48, "shaker": 76,
}

# Khuôn nhịp theo thể loại (danh sách (offset_beat, dur_beat))
RHYTHM_TEMPLATES = {
    "pop_verse": [(0.0, 1.0), (1.0, 0.5), (1.5, 0.5), (2.0, 1.0), (3.0, 1.0)],
    "pop_chorus": [(0.0, 0.5), (0.5, 0.5), (1.0, 0.5), (1.5, 0.5),
                   (2.0, 0.5), (2.5, 0.5), (3.0, 0.5), (3.5, 0.5)],
    "sparse": [(0.0, 1.0), (2.0, 1.0)],
    "edm_drop": [(0.0, 0.25), (0.5, 0.25), (1.0, 0.25), (1.5, 0.25),
                 (2.0, 0.25), (2.5, 0.25), (3.0, 0.25), (3.5, 0.25)],
    "ballad": [(0.0, 2.0), (2.0, 2.0)],
    "classical": [(0.0, 1.0), (1.0, 1.0), (2.0, 1.0), (3.0, 1.0)],
}

# Khuôn nhịp mặc định theo tên section (dùng FallbackComposer / RepairEngine.extend)
SECTION_RHYTHM = {
    "intro": "sparse", "verse": "pop_verse", "build": "pop_chorus",
    "chorus": "pop_chorus", "drop": "edm_drop", "break": "sparse",
    "bridge": "pop_verse", "theme": "classical", "variation": "pop_chorus",
    "coda": "ballad", "outro": "sparse",
}

# Âm vực an toàn theo nhạc cụ (low, high) — dùng MelodyShaper.tessitura
INSTRUMENT_RANGE = {
    "piano": (36, 96), "epiano": (48, 84), "strings": (48, 96),
    "synth": (48, 96), "pad": (36, 84), "guitar": (40, 84),
    "bass": (28, 52), "organ": (36, 84),
}