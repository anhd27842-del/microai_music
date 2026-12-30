"""CompositionPlan + CognitivePlanner."""
import dataclasses
from typing import List, Tuple


@dataclasses.dataclass
class CompositionPlan:
    genre: str = ""
    core_emotion: str = ""
    instrument_choice: str = ""
    target_bpm: int = 120
    key_choice: str = "C"
    scale_choice: str = "major"
    structure_plan: List[Tuple[str, float]] = dataclasses.field(default_factory=list)
    climax_section: str = "chorus"
    motif_strategy: str = "original"
    variation_ideas: List[str] = dataclasses.field(default_factory=list)
    avoid_repetition_level: float = 0.5
    persona_flavor: str = ""
    reasoning: List[str] = dataclasses.field(default_factory=list)

    def describe(self):
        lines = [
            "🧠 KẾ HOẠCH SÁNG TÁC CỦA AI:",
            f"  🎼 Thể loại        : {self.genre}",
            f"  💭 Cảm xúc chính   : {self.core_emotion}",
            f"  🎹 Nhạc cụ chọn    : {self.instrument_choice}",
            f"  🎚️ Nhịp độ         : {self.target_bpm} BPM",
            f"  🎯 Tông / Thang âm : {self.key_choice} ({self.scale_choice})",
            f"  🏔️ Điểm cao trào   : {self.climax_section}",
            f"  🎯 Chiến lược Motif: {self.motif_strategy}",
            f"  🎭 Cá tính          : {self.persona_flavor}",
            f"  📐 Cấu trúc        : {' → '.join(f'{n}({r*100:.0f}%)' for n, r in self.structure_plan)}",
        ]
        if self.reasoning:
            lines.append("  🧩 Lý do AI chọn:")
            for r in self.reasoning[:5]:
                lines.append(f"     • {r}")
        return "\n".join(lines)


class CognitivePlanner:
    @staticmethod
    def think(idea, base_spec, persona=None):
        reasoning = []
        idea_l = idea.lower()

        if any(k in idea_l for k in ["edm", "drop", "club", "dồn dập", "bùng nổ"]):
            genre = "EDM / Electronic"
            reasoning.append("Ý tưởng chứa từ khóa năng lượng điện tử → chọn EDM.")
        elif any(k in idea_l for k in ["jazz", "swing"]):
            genre = "Jazz"
            reasoning.append("Ý tưởng chứa từ khóa jazz → cấu trúc swing, hợp âm 7th.")
        elif any(k in idea_l for k in ["cổ điển", "classical", "giao hưởng"]):
            genre = "Classical"
            reasoning.append("Ý tưởng mang tính cổ điển → cấu trúc theme-variation-coda.")
        elif any(k in idea_l for k in ["buồn", "mưa", "đêm", "u sầu", "bi tráng"]):
            genre = "Ballad"
            reasoning.append("Ý tưởng u buồn → ballad chậm, thang âm thứ.")
        elif any(k in idea_l for k in ["thư giãn", "nhẹ nhàng", "chill", "lofi", "relax", "yên bình"]):
            genre = "Ballad"
            reasoning.append("Ý tưởng thư giãn → Ballad nhẹ, tempo vừa, major scale.")
        else:
            genre = "Pop"
            reasoning.append("Ý tưởng chung → chọn Pop làm khung nền.")

        if any(k in idea_l for k in ["buồn", "mưa", "đêm", "u sầu"]):
            emotion = "melancholic"
            reasoning.append("Cảm xúc buồn → minor scale, tempo chậm.")
        elif any(k in idea_l for k in ["thư giãn", "nhẹ nhàng", "chill", "lofi", "relax"]):
            emotion = "peaceful"
            reasoning.append("Cảm xúc thư giãn → major scale, tempo vừa.")
        elif any(k in idea_l for k in ["vui", "sáng", "hân hoan", "tươi"]):
            emotion = "uplifting"
            reasoning.append("Cảm xúc vui → major scale, tempo nhanh vừa.")
        elif any(k in idea_l for k in ["boss", "chiến", "kịch tính", "hào hùng"]):
            emotion = "tense / heroic"
            reasoning.append("Cảm xúc kịch tính → minor, tempo nhanh, drop mạnh.")
        else:
            emotion = "neutral"
            reasoning.append("Không rõ cảm xúc → giữ cân bằng major/minor.")

        instrument = base_spec.instrument
        if "piano" in idea_l or not instrument:
            instrument = "piano"
        elif any(k in idea_l for k in ["synth", "điện tử"]):
            instrument = "synth"
        elif any(k in idea_l for k in ["guitar", "ghita"]):
            instrument = "guitar"

        if genre.startswith("EDM"):
            structure = [("intro", 0.10), ("build", 0.20), ("drop", 0.35),
                         ("break", 0.15), ("drop", 0.20)]
            climax = "drop"
            reasoning.append("EDM cần build-up trước drop → cao trào ở drop 1 và 2.")
        elif genre == "Ballad":
            structure = [("intro", 0.12), ("verse", 0.33), ("chorus", 0.30),
                         ("bridge", 0.10), ("outro", 0.15)]
            climax = "chorus"
            reasoning.append("Ballad đi theo verse-chorus-bridge → cao trào ở chorus.")
        elif genre == "Classical":
            structure = [("intro", 0.10), ("theme", 0.30), ("variation", 0.30),
                         ("coda", 0.30)]
            climax = "variation"
            reasoning.append("Cổ điển theo theme → biến tấu → coda.")
        else:
            structure = [("intro", 0.08), ("verse", 0.28), ("chorus", 0.30),
                         ("verse", 0.18), ("chorus", 0.16)]
            climax = "chorus"
            reasoning.append("Pop dùng cấu trúc phổ biến intro-verse-chorus-verse-chorus.")

        persona_flavor = ""
        avoid_rep = 0.5
        if persona:
            persona_flavor = persona.get("personality", "")
            if persona_flavor in ("bùng nổ", "nhiệt huyết", "hoang dã"):
                avoid_rep = 0.7
                reasoning.append(f"Cá tính '{persona_flavor}' → tăng mức tránh lặp.")
            elif persona_flavor in ("trầm lắng", "mơ màng", "tĩnh tại"):
                avoid_rep = 0.3
                reasoning.append(f"Cá tính '{persona_flavor}' → giữ motif mộc mạc.")
            else:
                reasoning.append(f"Cá tính '{persona_flavor}' → cân bằng sáng tạo & ổn định.")

        return CompositionPlan(
            genre=genre,
            core_emotion=emotion,
            instrument_choice=instrument,
            target_bpm=base_spec.bpm,
            key_choice=base_spec.key,
            scale_choice=base_spec.scale_type,
            structure_plan=structure,
            climax_section=climax,
            motif_strategy="develop" if avoid_rep > 0.5 else "minimal",
            variation_ideas=[
                "Đảo quãng giai điệu ở chorus/drop",
                "Dịch giọng lên 2 cung ở nửa sau",
                "Thêm counter-melody khi cao trào",
            ],
            avoid_repetition_level=avoid_rep,
            persona_flavor=persona_flavor,
            reasoning=reasoning,
        )