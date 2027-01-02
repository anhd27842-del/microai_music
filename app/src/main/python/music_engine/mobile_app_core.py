"""
mobile_app_core.py - Lõi điều phối 1-process cho App Mobile Offline (v21.0).

Thuần Python, đóng gói các thao tác chính của màn hình mobile 1-trang:
  * generate_quick()        → Nút "Sinh 8 giây"
  * extend_track()          → Nút "Kéo dài thêm"
  * vary_track()            → Nút "Biến tấu" (MotifDNA)
  * render_piano_roll_svg() → Xem trước trực quan Piano Roll dạng SVG nhẹ (không cần PIL/matplotlib)
  * detect_safe_mode()      → Đọc /proc/meminfo (Linux/Android) để tự bật Safe Mode khi RAM thấp
"""
from __future__ import annotations

import html
import os
import random
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from . import theory as T
from .arranger import Arranger
from .groove_library import GrooveLibrary
from .memory_store import DashboardStore, SessionStore
from .midi_io import read_midi, write_midi
from .mobile_storage import PromptLibrary, SnapshotStore, TrackLibrary
from .motif_dna import MotifDNA
from .pipeline import MusicPipeline, PipelineResult
from .spec import IdeaParser, MusicSpec


def detect_safe_mode(ram_threshold_gb: float = 2.5) -> Dict:
    """Kiểm tra RAM khả dụng trên Linux/Android (/proc/meminfo) để tự bật Safe Mode."""
    mem_avail_gb: Optional[float] = None
    meminfo = Path("/proc/meminfo")
    if meminfo.exists():
        try:
            for line in meminfo.read_text(encoding="utf-8").splitlines():
                if line.startswith("MemAvailable:"):
                    kb = int(line.split()[1])
                    mem_avail_gb = round(kb / (1024 * 1024), 2)
                    break
        except Exception:
            mem_avail_gb = None
    safe = (mem_avail_gb is not None) and (mem_avail_gb < ram_threshold_gb)
    return {
        "safe_mode": safe,
        "mem_available_gb": mem_avail_gb,
        "recommended_seq_len": 256 if safe else 512,
        "recommended_chunk_tokens": 128 if safe else 192,
    }


def render_piano_roll_svg(midi_path: str | Path, out_svg: str | Path,
                          width: int = 800, height: int = 240) -> Path:
    """Vẽ piano roll SVG siêu nhẹ từ file MIDI (thuần Python, không cần PIL/matplotlib)."""
    md = read_midi(str(midi_path))
    out = Path(out_svg)
    out.parent.mkdir(parents=True, exist_ok=True)
    if not md or not md.tracks:
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">'
            f'<rect width="100%" height="100%" fill="#111827"/>'
            f'<text x="20" y="36" fill="#9ca3af" font-family="sans-serif" font-size="14">'
            f'Empty MIDI</text></svg>'
        )
        out.write_text(svg, encoding="utf-8")
        return out

    colors = ["#38bdf8", "#a78bfa", "#34d399", "#fbbf24", "#f472b6", "#fb7185", "#94a3b8"]
    total_beats = max(4.0, md.length_beats)
    pitches = [n[2] for tr in md.tracks if not tr.is_drum for n in tr.notes]
    p_min = min(pitches) - 2 if pitches else 48
    p_max = max(pitches) + 2 if pitches else 84
    p_span = max(12, p_max - p_min)

    pad_l, pad_t, pad_r, pad_b = 12, 24, 12, 16
    plot_w = max(100, width - pad_l - pad_r)
    plot_h = max(60, height - pad_t - pad_b)

    elems: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">',
        f'<rect width="{width}" height="{height}" rx="8" fill="#0f172a"/>',
        f'<text x="{pad_l}" y="16" fill="#e2e8f0" font-family="sans-serif" font-size="12">'
        f'{html.escape(Path(midi_path).name)} · {md.bpm:.0f} BPM · {md.length_sec:.1f}s · {md.n_notes} notes</text>',
    ]
    # Lưới bar
    bpb = float(md.time_signature[0] or 4)
    bar = 0
    while bar * bpb <= total_beats:
        x = pad_l + (bar * bpb / total_beats) * plot_w
        elems.append(f'<line x1="{x:.1f}" y1="{pad_t}" x2="{x:.1f}" y2="{pad_t + plot_h}" '
                     f'stroke="#1e293b" stroke-width="1"/>')
        bar += 1

    for ti, tr in enumerate(md.tracks):
        if tr.is_drum:
            continue
        color = colors[ti % len(colors)]
        for (s, d, p, v) in tr.notes:
            x = pad_l + (s / total_beats) * plot_w
            w = max(2.0, (d / total_beats) * plot_w)
            y = pad_t + plot_h - ((p - p_min) / p_span) * plot_h
            h = max(3.0, plot_h / p_span * 0.9)
            op = max(0.35, min(1.0, v / 120.0))
            elems.append(
                f'<rect x="{x:.1f}" y="{y - h:.1f}" width="{w:.1f}" height="{h:.1f}" '
                f'rx="1.5" fill="{color}" fill-opacity="{op:.2f}"/>'
            )

    elems.append("</svg>")
    out.write_text("\n".join(elems), encoding="utf-8")
    return out


class MobileAppCore:
    """Façade 1-process cho giao diện mobile offline (không cần mạng)."""

    def __init__(self, data_dir: str | Path = "./studio_data"):
        self.data_dir = Path(data_dir)
        self.out_dir = self.data_dir / "outputs"
        self.out_dir.mkdir(parents=True, exist_ok=True)
        db_path = self.data_dir / "mobile_studio.db"
        self.prompts = PromptLibrary(db_path)
        self.tracks = TrackLibrary(db_path)
        self.dashboard = DashboardStore(self.data_dir / "dashboard.db")
        self.sessions = SessionStore(self.data_dir / "sessions")
        self.snapshots = SnapshotStore(self.data_dir / "snapshots")

    def generate_quick(self, idea: str, *, duration_sec: float = 8.0,
                       groove: str = "", seed: Optional[int] = None,
                       save_prompt: bool = True,
                       session_id: Optional[str] = None) -> Dict:
        """Tương ứng nút 'Sinh 8 giây' trên màn hình mobile."""
        spec = IdeaParser.parse(idea)
        spec.duration_sec = max(4.0, float(duration_sec))
        if groove:
            spec.groove = groove
        spec.seed = int(seed if seed is not None else random.randint(1, 99999))

        sid = session_id or f"s_{spec.seed}"
        midi_path = self.out_dir / f"{sid}.mid"
        svg_path = self.out_dir / f"{sid}.svg"

        self.snapshots.save(sid, spec, seed=spec.seed)
        res = MusicPipeline.run(spec, str(midi_path), fallback=True, mp3=False, verbose=False)
        render_piano_roll_svg(midi_path, svg_path)

        has_drums = any(t.is_drum for t in res.tracks)
        track_id = self.tracks.record(
            spec, str(midi_path), score=res.score,
            duration_sec=spec.duration_sec, has_drums=has_drums,
            is_loopable=(spec.duration_sec <= 16.0),
        )
        self.dashboard.record(
            idea=idea, score=res.score, duration_sec=spec.duration_sec,
            elapsed_sec=0.0, midi_path=str(midi_path),
            verdict=res.report.verdict, seed=spec.seed,
        )
        self.sessions.save(sid, idea, spec, seed=spec.seed, result={
            "midi_path": str(midi_path),
            "svg_path": str(svg_path),
            "score": round(res.score, 1),
            "track_id": track_id,
        })
        if save_prompt:
            self.prompts.save(idea, spec=spec, seed=spec.seed,
                              tags=self.tracks.auto_tags(spec, duration_sec=spec.duration_sec,
                                                         has_drums=has_drums))
        return {
            "session_id": sid,
            "midi_path": str(midi_path),
            "svg_path": str(svg_path),
            "score": round(res.score, 1),
            "verdict": res.report.verdict,
            "groove": GrooveLibrary.auto_pick(spec),
            "tracks": len(res.tracks),
            "notes": len(res.notes),
            "track_id": track_id,
        }

    def extend_track(self, session_id: str, add_sec: float = 8.0) -> Dict:
        """Tương ứng nút 'Kéo dài thêm' — giữ nguyên ý tưởng/spec/seed, tăng độ dài."""
        sess = self.sessions.load(session_id)
        spec_data = sess.get("spec", {})
        spec = MusicSpec(**{k: v for k, v in spec_data.items() if k in MusicSpec.__dataclass_fields__})
        spec.duration_sec = min(180.0, float(spec.duration_sec) + float(add_sec))
        return self.generate_quick(
            sess.get("idea", spec.idea),
            duration_sec=spec.duration_sec,
            groove=spec.groove,
            seed=sess.get("seed", spec.seed),
            save_prompt=False,
            session_id=f"{session_id}_ext",
        )

    def vary_track(self, session_id: str, variant: str = "invert") -> Dict:
        """Tương ứng nút 'Biến tấu' — lấy MotifDNA từ bản trước và tạo phiên bản mới."""
        sess = self.sessions.load(session_id)
        prev_midi = sess.get("result", {}).get("midi_path")
        if not prev_midi or not Path(prev_midi).exists():
            return self.generate_quick(sess.get("idea", "nhạc chill"), save_prompt=False)
        md = read_midi(prev_midi)
        melody = md.tracks[0].notes if (md and md.tracks) else []
        dna = MotifDNA.extract(melody)
        varied = dna.render(variant=variant)
        new_sid = f"{session_id}_{variant}"
        spec_data = sess.get("spec", {})
        spec = MusicSpec(**{k: v for k, v in spec_data.items() if k in MusicSpec.__dataclass_fields__})
        out_midi = self.out_dir / f"{new_sid}.mid"
        out_svg = self.out_dir / f"{new_sid}.svg"
        # Dùng seed mới để Arranger tạo biến thể hài hoà hơn
        return self.generate_quick(
            sess.get("idea", spec.idea),
            duration_sec=spec.duration_sec,
            groove=spec.groove,
            seed=int(sess.get("seed", 42)) + max(1, len(varied)),
            save_prompt=False,
            session_id=new_sid,
        )


# ============================================================================
# Module-level wrappers cho Kotlin / Chaquopy (MusicViewModel.kt)
# ============================================================================
def _build_spec_from_params(mood: str, key: str, bpm: int,
                            instrument: str, groove: str,
                            duration_sec: float, seed: Optional[int] = None) -> MusicSpec:
    from .constants import KEY_ROOTS, SCALES

    idea = f"nhạc {mood} {instrument} tông {key} {int(bpm)}bpm"
    if groove:
        idea += f" {groove}"
    spec = IdeaParser.parse(idea)
    if key in KEY_ROOTS:
        spec.key = key
        spec.root_pitch = KEY_ROOTS[key]
        if key.endswith("m") and "minor" in SCALES:
            spec.scale_type = "minor"
    spec.bpm = max(60, min(200, int(bpm)))
    if instrument:
        spec.instrument = instrument.strip().lower()
    if mood:
        spec.mood = mood.strip().lower()
    if groove:
        spec.groove = groove.strip().lower().replace("-", "_").replace(" ", "_")
    spec.duration_sec = max(4.0, float(duration_sec))
    spec.seed = int(seed if seed is not None else random.randint(1, 999999))
    return spec


def _render_svg_string(midi_path: str | Path, width: int = 800, height: int = 240) -> str:
    """Trả về chuỗi SVG trực tiếp (dùng nhúng HTML cho WebView trên Android)."""
    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".svg", delete=False) as tf:
        tmp_path = Path(tf.name)
    try:
        render_piano_roll_svg(midi_path, tmp_path, width=width, height=height)
        return tmp_path.read_text(encoding="utf-8")
    finally:
        try:
            tmp_path.unlink(missing_ok=True)
        except Exception:
            pass


def extract_piano_roll_notes(midi_path: str | Path, max_notes: int = 420) -> Tuple[List[Dict], float]:
    """Extracts compact note dicts directly for native Android Compose PianoRollCanvas."""
    md = read_midi(str(midi_path))
    if not md or not md.tracks:
        return [], 8.0
    items: List[Dict] = []
    for tr in md.tracks:
        tname = (tr.name or "melody").lower()
        is_drum = bool(tr.is_drum)
        for (s, d, p, v) in tr.notes:
            items.append({
                "s": round(float(s), 3),
                "d": round(float(d), 3),
                "p": int(p),
                "v": int(v),
                "t": tname,
                "drum": is_drum,
            })
            if len(items) >= max_notes:
                break
        if len(items) >= max_notes:
            break
    return items, round(float(max(4.0, md.length_beats)), 2)


def generate_quick(mood: str = "thư giãn", key: str = "C", bpm: int = 100,
                   instrument: str = "piano", groove: str = "pop_straight",
                   duration_sec: float = 8.0,
                   midi_path: Optional[str] = None,
                   seed: Optional[int] = None) -> Dict:
    """Wrapper cấp module cho Chaquopy: py.getModule('music_engine.mobile_app_core').callAttr('generate_quick', ...)."""
    spec = _build_spec_from_params(mood, key, bpm, instrument, groove, duration_sec, seed=seed)
    out_path = str(midi_path or Path(f"./output_{spec.seed}.mid"))
    res = MusicPipeline.run(spec, out_path, fallback=True, mp3=False, verbose=False)
    md = read_midi(out_path)
    total_dur = round(float(md.length_sec), 2) if md else round(float(spec.duration_sec), 2)
    svg = _render_svg_string(out_path)
    pr_notes, total_beats = extract_piano_roll_notes(out_path)
    return {
        "midi_path": out_path,
        "score": round(float(res.score), 1),
        "notes": int(md.n_notes if md else len(res.notes)),
        "duration": total_dur,
        "total_beats": total_beats,
        "verdict": res.report.verdict,
        "groove": GrooveLibrary.auto_pick(spec),
        "tracks": len(res.tracks),
        "seed": spec.seed,
        "piano_roll_svg": svg,
        "piano_roll_notes": pr_notes,
    }


def _normalize_model_tokens(model_tokens) -> List[int]:
    """Chuẩn hoá token đầu vào từ Kotlin/Chaquopy (list, array hoặc chuỗi '1,2,3')."""
    if model_tokens is None:
        return []
    if isinstance(model_tokens, str):
        raw = [x for x in model_tokens.replace(";", ",").replace(" ", ",").split(",") if x]
        try:
            return [int(float(x)) for x in raw]
        except Exception:
            return []
    out: List[int] = []
    try:
        for tok in model_tokens:
            out.append(int(tok))
    except Exception:
        return out
    return out


def _tokens_to_melody_notes(model_tokens: List[int], spec: MusicSpec, total_beats: float) -> List[Tuple[float, float, int, int]]:
    """Chuyển trực tiếp chuỗi token từ model AI (ONNX) thành giai điệu theo thang âm & nhịp."""
    from .constants import SCALES

    scale_pcs = SCALES.get(getattr(spec, "scale_type", "major"), [0, 2, 4, 5, 7, 9, 11])
    root = int(getattr(spec, "root_pitch", 60))
    # Tạo 2 quãng tám khả dụng theo key/scale
    palette = sorted({root - 12 + pc for pc in scale_pcs} | {root + pc for pc in scale_pcs} | {root + 12 + pc for pc in scale_pcs})
    palette = [p for p in palette if 50 <= p <= 81] or [60, 62, 64, 65, 67, 69, 71, 72]

    dur_choices = [0.25, 0.5, 0.5, 0.75, 1.0, 1.0, 1.5]
    notes: List[Tuple[float, float, int, int]] = []
    cur_beat = 0.0
    i = 0
    while cur_beat < total_beats - 0.2 and i < max(len(model_tokens), 16):
        tok = abs(int(model_tokens[i % len(model_tokens)]))
        pitch = palette[tok % len(palette)]
        dur = dur_choices[(tok // 7 + i) % len(dur_choices)]
        if cur_beat + dur > total_beats:
            dur = max(0.25, total_beats - cur_beat)
        vel = 72 + (tok % 44)
        notes.append((round(cur_beat, 3), round(dur, 3), pitch, vel))
        # Cho phép nghỉ nhẹ sau mỗi vài nốt
        gap = 0.25 if (tok % 9 == 0) else 0.0
        cur_beat += dur + gap
        i += 1
    return notes


def generate_quick_studio(
    mood: str = "thư giãn",
    key: str = "C",
    bpm: int = 100,
    instrument: str = "piano",
    groove: str = "pop_straight",
    duration_sec: float = 8.0,
    midi_path: Optional[str] = None,
    seed: Optional[int] = None,
    harmonic_intent: str = "uplifting",
    emotional_arc: str = "hero_journey",
    counterpoint_enabled: bool = False,
    vocal_guide_enabled: bool = False,
    cover_style: str = "none",
    ambient_mode: bool = False,
    loop_stinger_mode: str = "full",
    lyrics_text: str = "",
    explain_why: bool = False,
    model_tokens: Optional[List[int]] = None,
    engine_mode: str = "python",
) -> Dict:
    """Extended mobile wrapper: bắt buộc dùng token AI (ONNX) khi engine_mode='onnx' ('ptl' là alias cũ)."""
    from . import studio_features as sf
    from .harmony_engine import HarmonyEngine
    from .quality_gate import QualityGate
    from .structure_engine import StructureEngine

    spec = _build_spec_from_params(mood, key, bpm, instrument, groove, duration_sec, seed=seed)
    sf.apply_harmonic_intent(spec, harmonic_intent)
    if cover_style and cover_style.lower() != "none":
        sf.apply_cover_style(spec, cover_style)
    spec.use_counter_melody = bool(counterpoint_enabled)

    out_path = str(midi_path or Path(f"./output_{spec.seed}.mid"))

    use_ai = str(engine_mode).lower() in ("onnx", "ptl")
    if use_ai:
        tokens = _normalize_model_tokens(model_tokens)
        if len(tokens) < 4:
            raise ValueError("Chế độ AI Model (ONNX) yêu cầu token hợp lệ từ model. Không tự chuyển về Python thuần.")
        total_beats_target = max(8.0, spec.duration_sec * spec.bpm / 60.0)
        melody = _tokens_to_melody_notes(tokens, spec, total_beats_target)
        structure = StructureEngine.build(spec)
        harmony = HarmonyEngine.build_plan(spec, structure.spans, melody, rng=random.Random(spec.seed))
        rep = QualityGate.evaluate(melody, spec, harmony, structure)
        tracks = list(Arranger.build(spec, melody, harmony, structure, rng=random.Random(spec.seed)))
        if not tracks:
            from .midi_io import Track
            tr = Track("Melody", 0, 0)
            tr.notes = melody
            tracks = [tr]
        else:
            tracks[0].notes = melody
        score_val = float(rep.total)
        verdict_val = rep.verdict
    else:
        res = MusicPipeline.run(spec, out_path, fallback=True, mp3=False, verbose=False)
        tracks = list(res.tracks)
        score_val = float(res.score)
        verdict_val = res.report.verdict

    total_beats = max((n[0] + n[1] for tr in tracks for n in tr.notes), default=(spec.duration_sec * spec.bpm / 60.0))

    if tracks:
        mel_track = tracks[0]
        if lyrics_text:
            mel_track.notes = sf.apply_lyrics_rhythm(mel_track.notes, lyrics_text)
        if emotional_arc and emotional_arc.lower() != "flat":
            mel_track.notes = sf.apply_emotional_arc(mel_track.notes, total_beats, emotional_arc)
        if counterpoint_enabled and not any((t.name or "").lower() == "counter" for t in tracks):
            tracks.append(sf.generate_counterpoint_track(mel_track.notes))
        if vocal_guide_enabled and not any((t.name or "").lower() == "vocalguide" for t in tracks):
            tracks.append(sf.generate_vocal_guide_track(mel_track.notes, lyrics=lyrics_text))
        if ambient_mode:
            tracks = sf.apply_ambient_mode(tracks)
        if loop_stinger_mode in ("loop", "stinger"):
            tracks = sf.apply_loop_or_stinger(tracks, total_beats, loop_stinger_mode)

        write_midi(out_path, tracks, bpm=spec.bpm,
                   time_signature=getattr(spec, "time_signature", (4, 4)),
                   key_name=getattr(spec, "key", "C"))

    md = read_midi(out_path)
    total_dur = round(float(md.length_sec), 2) if md else round(float(spec.duration_sec), 2)
    pr_notes, out_beats = extract_piano_roll_notes(out_path)
    explain = (
        sf.explain_track_decisions(out_path, mood, key, spec.bpm, spec.groove, harmonic_intent, emotional_arc)
        if explain_why else ""
    )
    return {
        "midi_path": out_path,
        "score": round(score_val, 1),
        "notes": int(md.n_notes if md else sum(len(t.notes) for t in tracks)),
        "duration": total_dur,
        "total_beats": out_beats,
        "verdict": verdict_val,
        "groove": GrooveLibrary.auto_pick(spec),
        "tracks": len(tracks),
        "seed": spec.seed,
        "engine_used": "AI.onnx" if use_ai else "Python",
        "piano_roll_notes": pr_notes,
        "explain": explain,
    }


def vary_track(prev_midi_path: str, mood: str = "thư giãn", key: str = "C",
               bpm: int = 100, instrument: str = "piano",
               groove: str = "pop_straight", duration_sec: float = 8.0,
               out_midi_path: Optional[str] = None,
               variant: str = "invert") -> Dict:
    """Sinh biến tấu từ file MIDI trước bằng MotifDNA."""
    prev_seed = 42
    if prev_midi_path and Path(prev_midi_path).exists():
        md = read_midi(prev_midi_path)
        mel = md.tracks[0].notes if (md and md.tracks) else []
        dna = MotifDNA.extract(mel)
        prev_seed = abs(hash(dna.fingerprint + variant)) % 900000 + 1
    out_path = out_midi_path or str(Path(prev_midi_path).with_name(f"varied_{random.randint(1000, 99999)}.mid"))
    return generate_quick(mood, key, bpm, instrument, groove, duration_sec,
                          midi_path=out_path, seed=prev_seed)


def extend_track(prev_midi_path: str, mood: str = "thư giãn", key: str = "C",
                 bpm: int = 100, instrument: str = "piano",
                 groove: str = "pop_straight",
                 current_duration_sec: float = 8.0,
                 add_sec: float = 8.0,
                 out_midi_path: Optional[str] = None) -> Dict:
    """Kéo dài thêm add_sec giây từ cấu hình hiện tại."""
    new_dur = min(180.0, max(8.0, float(current_duration_sec) + float(add_sec)))
    out_path = out_midi_path or str(Path(prev_midi_path).with_name(f"extended_{int(new_dur)}s.mid"))
    return generate_quick(mood, key, bpm, instrument, groove, new_dur, midi_path=out_path)


def get_dropdown_options() -> Dict:
    """Trả về các danh sách dropdown động từ constants.py & GrooveLibrary."""
    from .constants import INSTRUMENTS, KEY_ROOTS

    return {
        "moods": ["thư giãn", "vui", "buồn", "sôi động", "lãng mạn", "epic", "huyền bí"],
        "keys": list(KEY_ROOTS.keys()),
        "bpms": [60, 80, 100, 120, 140, 160, 180, 200],
        "instruments": list(INSTRUMENTS.keys()),
        "grooves": GrooveLibrary.list_templates(),
    }


def get_mix_summary(midi_path: str) -> List[Dict]:
    """Tóm tắt các track, volume CC7, pan CC10, số nốt cho nút Mix."""
    from .mix_assistant import MixAssistant

    md = read_midi(midi_path)
    if not md:
        return []
    return MixAssistant.report(md.tracks)


def apply_mix_controls(midi_path: str, volumes: str = "", pans: str = "") -> bool:
    """Ghi đè CC7 (volume) / CC10 (pan) của từng track theo thiết lập người dùng.

    volumes/pans: chuỗi dạng "Melody:112,Arp:72" (rỗng = giữ nguyên).
    Ghi ra file tạm rồi thay thế nguyên tử để không làm hỏng MIDI đang dùng.
    """
    import os
    from .midi_io import write_midi

    def parse(spec: str) -> Dict[str, int]:
        out: Dict[str, int] = {}
        for part in str(spec or "").replace(";", ",").split(","):
            if ":" not in part:
                continue
            name, _, val = part.partition(":")
            name = name.strip().lower()
            if not name:
                continue
            try:
                out[name] = max(0, min(127, int(float(val.strip()))))
            except Exception:
                continue
        return out

    vol_map = parse(volumes)
    pan_map = parse(pans)
    if not vol_map and not pan_map:
        return False
    md = read_midi(midi_path)
    if not md or not md.tracks:
        return False
    changed = False
    for tr in md.tracks:
        key = (tr.name or "").strip().lower()
        if key in vol_map:
            val = vol_map[key]
            tr.cc = [c for c in tr.cc if c[1] != 7] + [(0.0, 7, val)]
            changed = True
        if key in pan_map:
            val = pan_map[key]
            tr.cc = [c for c in tr.cc if c[1] != 10] + [(0.0, 10, val)]
            changed = True
        tr.cc = sorted(tr.cc, key=lambda c: c[0])
    if not changed:
        return False
    tmp_path = midi_path + ".mix.tmp"
    ok = write_midi(
        tmp_path,
        md.tracks,
        bpm=md.bpm,
        time_signature=md.time_signature,
        tpb=md.tpb,
        key_name="",
    )
    if not ok:
        try:
            os.remove(tmp_path)
        except Exception:
            pass
        return False
    try:
        os.replace(tmp_path, midi_path)
        return True
    except Exception:
        try:
            os.remove(tmp_path)
        except Exception:
            pass
        return False


def get_motif_dna_summary(midi_path: str) -> Dict:
    """Trích xuất DNA motif ngắn từ file MIDI cho nút DNA."""
    md = read_midi(midi_path)
    if not md or not md.tracks:
        return {"length": 0, "fingerprint": "", "intervals": [], "contour": []}
    dna = MotifDNA.extract(md.tracks[0].notes)
    d = dna.to_dict()
    d["length"] = dna.length
    d["total_beats"] = round(dna.total_beats, 2)
    return d


def ab_compare_tracks(midi_a: str, midi_b: str) -> Dict:
    from .studio_features import ab_compare_tracks as _ab
    return _ab(midi_a, midi_b)


def diff_midi_tracks(midi_a: str, midi_b: str) -> Dict:
    from .studio_features import diff_midi_tracks as _diff
    return _diff(midi_a, midi_b)


def export_learning_curve_png(out_path: str) -> str:
    from .studio_features import export_learning_curve_png as _exp
    return str(_exp(out_path))


def explain_track_decisions(midi_path: str, mood: str, key: str, bpm: int,
                            groove: str, harmonic_intent: str = "uplifting",
                            emotional_arc: str = "hero_journey") -> str:
    from .studio_features import explain_track_decisions as _expl
    return _expl(midi_path, mood, key, bpm, groove, harmonic_intent, emotional_arc)
