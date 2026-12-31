"""MusicSpec + IdeaParser."""
import dataclasses
from typing import List, Tuple
from .constants import KEY_ROOTS


@dataclasses.dataclass
class MusicSpec:
    idea: str = ""
    bpm: int = 120
    time_signature: Tuple[int, int] = (4, 4)
    beats_per_bar: float = 4.0
    key: str = "C"
    root_pitch: int = 60
    scale_type: str = "major"
    progression_name: str = "uplifting"
    structure: str = "pop"
    sections: List[Tuple[str, float]] = dataclasses.field(default_factory=list)
    instrument: str = "piano"
    use_multitrack: bool = True
    use_harmony: bool = True
    use_drums: bool = True
    use_motif: bool = True
    use_voice_leading: bool = True
    use_counter_melody: bool = True
    use_midi_cc: bool = True
    use_scale_constraint: bool = True
    use_audio_render: bool = True
    swing: float = 0.0
    temperature: float = 0.9
    rep_penalty: float = 1.12
    top_p: float = 0.95
    top_k: int = 50
    no_repeat_ngram: int = 4
    mood: str = "neutral"
    energy: float = 0.5
    density: float = 1.0
    duration_sec: float = 30.0
    bar_snap: bool = False
    max_leap: int = 12
    seed: int = 42
    groove: str = ""
    use_mix_assistant: bool = True


class IdeaParser:
    MOOD_LEXICON = {
        "boss": {"energy": 0.95, "temp": +0.15, "structure": "edm",
                 "scale": "minor", "bpm": 150, "prog": "dark"},
        "dồn dập": {"energy": 0.90, "temp": +0.10, "structure": "edm",
                    "scale": "minor", "bpm": 160, "prog": "edm"},
        "chiến": {"energy": 0.90, "temp": +0.10, "structure": "edm",
                  "scale": "minor", "bpm": 145, "prog": "dark"},
        "epic": {"energy": 0.85, "temp": +0.05, "structure": "classical",
                 "scale": "minor", "bpm": 110, "prog": "epic"},
        "buồn": {"energy": 0.30, "temp": -0.05, "structure": "ballad",
                 "scale": "minor", "bpm": 70, "prog": "sad"},
        "mưa": {"energy": 0.35, "temp": -0.05, "structure": "ballad",
                "scale": "minor", "bpm": 72, "prog": "sad"},
        "đêm": {"energy": 0.30, "temp": -0.05, "structure": "ballad",
                "scale": "minor", "bpm": 68, "prog": "sad"},
        "chill": {"energy": 0.30, "temp": -0.05, "structure": "ballad",
                  "scale": "major", "bpm": 80, "prog": "uplifting"},
        "lãng mạn": {"energy": 0.40, "temp": -0.02, "structure": "ballad",
                     "scale": "major", "bpm": 75, "prog": "uplifting"},
        "vui": {"energy": 0.70, "temp": +0.02, "structure": "pop",
                "scale": "major", "bpm": 120, "prog": "uplifting"},
        "sôi động": {"energy": 0.80, "temp": +0.05, "structure": "pop",
                     "scale": "major", "bpm": 128, "prog": "uplifting"},
        "cổ điển": {"energy": 0.55, "temp": -0.02, "structure": "classical",
                    "scale": "major", "bpm": 90, "prog": "classical"},
        "jazz": {"energy": 0.55, "temp": +0.03, "structure": "classical",
                 "scale": "dorian", "bpm": 100, "prog": "jazz"},
        "blues": {"energy": 0.60, "temp": +0.02, "structure": "classical",
                  "scale": "minor", "bpm": 95, "prog": "blues"},
        "rock": {"energy": 0.85, "temp": +0.08, "structure": "pop",
                 "scale": "minor", "bpm": 130, "prog": "epic"},
        "thư giãn": {"energy": 0.30, "temp": -0.05, "structure": "ballad",
                     "scale": "major", "bpm": 80, "prog": "uplifting"},
        "nhẹ nhàng": {"energy": 0.30, "temp": -0.05, "structure": "ballad",
                      "scale": "major", "bpm": 78, "prog": "uplifting"},
        "lofi": {"energy": 0.30, "temp": -0.04, "structure": "ballad",
                 "scale": "major", "bpm": 82, "prog": "uplifting"},
        "hào hùng": {"energy": 0.88, "temp": +0.06, "structure": "classical",
                     "scale": "minor", "bpm": 120, "prog": "epic"},
        "kịch tính": {"energy": 0.90, "temp": +0.08, "structure": "edm",
                      "scale": "minor", "bpm": 140, "prog": "dark"},
        "tươi sáng": {"energy": 0.65, "temp": +0.02, "structure": "pop",
                      "scale": "major", "bpm": 115, "prog": "uplifting"},
        "u sầu": {"energy": 0.30, "temp": -0.06, "structure": "ballad",
                  "scale": "minor", "bpm": 65, "prog": "sad"},
        "huyền bí": {"energy": 0.50, "temp": +0.02, "structure": "classical",
                     "scale": "phrygian", "bpm": 85, "prog": "dark"},
    }
    INSTRUMENT_LEXICON = {
        "piano": ["piano", "dương cầm"],
        "epiano": ["epiano"],
        "strings": ["strings", "dây", "violin", "cello"],
        "synth": ["synth", "điện tử"],
        "pad": ["pad", "ambient"],
        "guitar": ["guitar", "ghita"],
        "bass": ["bass"],
        "organ": ["organ"],
    }
    SWING_LEXICON = {"swing": 0.25, "shuffle": 0.20, "jazz": 0.25, "blues": 0.20}

    @classmethod
    def parse(cls, text):
        spec = MusicSpec(idea=text)
        text_l = text.lower()

        best_mood, best_score = None, -1.0
        for kw, cfg in cls.MOOD_LEXICON.items():
            if kw in text_l and len(kw) > best_score:
                best_score, best_mood = len(kw), kw
        if best_mood:
            cfg = cls.MOOD_LEXICON[best_mood]
            spec.energy = cfg["energy"]
            spec.temperature = max(0.3, min(1.5, 0.9 + cfg["temp"]))
            spec.structure = cfg["structure"]
            spec.scale_type = cfg["scale"]
            spec.bpm = cfg["bpm"]
            spec.progression_name = cfg["prog"]
            spec.mood = best_mood

        for inst, kws in cls.INSTRUMENT_LEXICON.items():
            if any(kw in text_l for kw in kws):
                spec.instrument = inst
                break

        for kw, sw in cls.SWING_LEXICON.items():
            if kw in text_l:
                spec.swing = sw
                break

        if spec.scale_type == "minor":
            spec.key = "Am" if spec.key == "C" else spec.key
        spec.root_pitch = KEY_ROOTS.get(spec.key, 60)
        spec.density = 0.6 + spec.energy * 0.8
        spec.sections = cls._sections_for(spec.structure)
        spec.use_multitrack = spec.energy > 0.3
        spec.use_harmony = spec.energy < 0.9
        spec.use_drums = spec.energy > 0.5
        return spec

    @classmethod
    def _sections_for(cls, structure):
        return {
            "pop": [("intro", 0.08), ("verse", 0.28), ("chorus", 0.30),
                    ("verse", 0.18), ("chorus", 0.16)],
            "ballad": [("intro", 0.12), ("verse", 0.33), ("chorus", 0.30),
                       ("bridge", 0.10), ("outro", 0.15)],
            "edm": [("intro", 0.10), ("build", 0.20), ("drop", 0.35),
                    ("break", 0.15), ("drop", 0.20)],
            "classical": [("intro", 0.10), ("theme", 0.30),
                          ("variation", 0.30), ("coda", 0.30)],
        }.get(structure, [])