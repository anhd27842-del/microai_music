"""PersonalIdentity + lịch sử."""
import dataclasses
import hashlib
import json
import os
import random
from datetime import datetime
from typing import Dict, List

from .constants import NAME_POOL, PERSONALITY_TAGS


@dataclasses.dataclass
class PersonalIdentity:
    name: str = ""
    seed: int = 0
    fingerprint: str = ""
    birthday: str = ""
    age_days: int = 0
    personality: str = ""
    favorite_thing: str = ""
    idea: str = ""
    mood: str = ""
    bpm: int = 0
    key: str = ""
    scale: str = ""
    structure: str = ""
    instrument: str = ""
    duration: float = 0.0
    file_mid: str = ""
    file_mp3: str = ""
    score_total: float = 0.0
    score_in_scale: float = 0.0
    score_chord: float = 0.0
    score_jump: float = 0.0
    score_bar_align: float = 0.0
    score_stability: float = 0.0
    score_novelty: float = 0.0
    motif_fingerprint: str = ""
    pitch_contour: List[int] = dataclasses.field(default_factory=list)
    note_counts: Dict = dataclasses.field(default_factory=dict)
    temperature: float = 0.0
    rep_penalty: float = 0.0
    parent_a: str = ""
    parent_b: str = ""
    plan_genre: str = ""
    plan_emotion: str = ""
    plan_reasoning: List[str] = dataclasses.field(default_factory=list)
    cocreated: bool = False
    batch_id: str = ""
    candidate_idx: int = 0
    n_candidates: int = 0

    @staticmethod
    def create(spec, seed_val, file_mid, score, melody, chords, bass,
               counter, arp, pad, duration, parent_a="", parent_b="",
               plan=None, cocreated=False, novelty_tracker=None,
               batch_id="", candidate_idx=0, n_candidates=0):
        rng = random.Random(seed_val)
        name = rng.choice(NAME_POOL)
        personality = rng.choice(PERSONALITY_TAGS)
        fp = hashlib.md5(
            f"{seed_val}|{spec.idea}|{file_mid}".encode("utf-8")
        ).hexdigest()[:8].upper()

        motif_fp = ""
        contour = []
        if melody and novelty_tracker:
            motif_fp = novelty_tracker.compute_fingerprint(melody)
            contour = list(novelty_tracker.compute_contour(melody))

        return PersonalIdentity(
            name=name, seed=seed_val, fingerprint=fp,
            birthday=datetime.now().isoformat(timespec="seconds"),
            age_days=0, personality=personality,
            favorite_thing=f"{spec.structure}/{spec.instrument}",
            idea=spec.idea, mood=spec.mood, bpm=spec.bpm, key=spec.key,
            scale=spec.scale_type, structure=spec.structure,
            instrument=spec.instrument, duration=round(duration, 2),
            file_mid=os.path.basename(file_mid),
            file_mp3=os.path.basename(file_mid.replace(".mid", ".mp3")),
            score_total=round(score.get("total", 0), 1),
            score_in_scale=round(score.get("metrics", {}).get("in_scale", score.get("in_scale", 0)), 3),
            score_chord=round(score.get("metrics", {}).get("strong_consonance", score.get("scores", {}).get("harmony", 0)), 3),
            score_jump=round(score.get("metrics", {}).get("jump_ratio", 0), 3),
            score_bar_align=round(score.get("metrics", {}).get("bar_align", 0), 3),
            score_stability=round(score.get("scores", {}).get("dynamics", 0), 3),
            score_novelty=round(score.get("metrics", {}).get("novelty", score.get("scores", {}).get("novelty", 1.0)), 3),
            motif_fingerprint=motif_fp, pitch_contour=contour,
            note_counts={
                "melody": len(melody), "chords": len(chords),
                "bass": len(bass), "counter": len(counter),
                "arp": len(arp), "pad": len(pad),
            },
            temperature=spec.temperature, rep_penalty=spec.rep_penalty,
            parent_a=parent_a, parent_b=parent_b,
            plan_genre=plan.genre if plan else "",
            plan_emotion=plan.core_emotion if plan else "",
            plan_reasoning=plan.reasoning if plan else [],
            cocreated=cocreated, batch_id=batch_id,
            candidate_idx=candidate_idx, n_candidates=n_candidates,
        )


def append_identity(identity, history_txt, history_jsonl):
    lines = [
        "=" * 72,
        f"🎵 {identity.name}  [{identity.fingerprint}]"
        + ("  🤝" if identity.cocreated else ""),
        "=" * 72,
        f"  ⏰ Birthday      : {identity.birthday}",
        f"  🎲 Seed          : {identity.seed}",
        f"  🪪 Fingerprint   : {identity.fingerprint}",
        f'  💭 Idea          : "{identity.idea}"',
        f"  🎭 Personality   : {identity.personality}",
        f"  🧠 Plan Genre    : {identity.plan_genre}",
        f"  💭 Plan Emotion  : {identity.plan_emotion}",
        f"  🎵 Mood          : {identity.mood}",
        f"  🎚️ BPM          : {identity.bpm}",
        f"  🎯 Key           : {identity.key} ({identity.scale})",
        f"  🎼 Structure     : {identity.structure}",
        f"  🎹 Instrument    : {identity.instrument}",
        f"  📏 Duration      : {identity.duration}s",
        f"  🌡️ Temp / Rep   : {identity.temperature:.2f} / {identity.rep_penalty:.2f}",
    ]
    if identity.batch_id:
        lines.append(
            f"  📦 Batch         : {identity.batch_id} | "
            f"Candidate {identity.candidate_idx+1}/{identity.n_candidates}"
        )
    if identity.parent_a:
        lines.append(f"  🧬 Parents       : {identity.parent_a} × {identity.parent_b}")
    if identity.plan_reasoning:
        lines.append("  🧩 AI reasoning  :")
        for r in identity.plan_reasoning[:4]:
            lines.append(f"     • {r}")
    lines.append(
        f"  📊 Score         : {identity.score_total}/100 "
        f"(scale={identity.score_in_scale*100:.0f}%, "
        f"chord={identity.score_chord*100:.0f}%, "
        f"jump={identity.score_jump*100:.1f}%, "
        f"bar_align={identity.score_bar_align*100:.0f}%, "
        f"stability={identity.score_stability*100:.0f}%, "
        f"novelty={identity.score_novelty*100:.0f}%)"
    )
    lines.append(f"  🎼 Notes         : {identity.note_counts}")
    lines.append(
        f"  📁 Files         : midi/{identity.file_mid}, mp3/{identity.file_mp3}"
    )
    lines.append("")
    with open(history_txt, "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    with open(history_jsonl, "a", encoding="utf-8") as f:
        f.write(json.dumps(dataclasses.asdict(identity),
                           ensure_ascii=False) + "\n")


def load_history(history_jsonl):
    records = []
    if not history_jsonl.exists():
        return records
    with open(history_jsonl, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except Exception:
                pass
    return records


def find_by_fingerprint(history_jsonl, fp):
    for r in load_history(history_jsonl):
        if r.get("fingerprint", "").upper() == fp.upper():
            return r
    return None