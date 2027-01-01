"""
AI Music Studio 18.0 - Modular Edition (Anti-Bad-Music Upgrade).

Nạp lười (lazy import) để:
  * `import music_engine` không kéo theo torch/numpy/mido khi chưa cần
  * chạy được pipeline thuần Python (fallback composer) ở máy thiếu thư viện
  * khởi động CLI nhanh hơn rõ rệt
"""
from __future__ import annotations

import importlib
from typing import Any

__version__ = "21.0.0"

# tên public -> module chứa nó
_EXPORTS = {
    # constants / utils
    "SCALES": "constants", "PROGRESSIONS": "constants",
    "SECTION_PROGRESSIONS": "constants", "DYNAMIC_ARC": "constants",
    "SECTION_LAYERS": "constants", "INSTRUMENTS": "constants",
    "KEY_ROOTS": "constants", "NAME_POOL": "constants",
    "PERSONALITY_TAGS": "constants", "FALLBACK_SPELL": "constants",
    "GM_DRUMS": "constants", "RHYTHM_TEMPLATES": "constants",
    "SECTION_TEXTURE": "constants", "SECTION_RHYTHM": "constants",
    "INSTRUMENT_RANGE": "constants",
    "safe_call": "utils", "sanitize_idea": "utils",
    "auto_repair_notes": "utils", "StateManager": "utils",
    "VietnameseSpellCorrector": "spell_corrector",
    # nền tảng mới
    "theory": "theory",
    "Track": "midi_io", "MidiData": "midi_io", "write_midi": "midi_io",
    "read_midi": "midi_io", "notes_from_midi": "midi_io", "midi_info": "midi_io",
    "HarmonyEngine": "harmony_engine", "ChordPlan": "harmony_engine",
    "RhythmEngine": "rhythm_engine",
    "MelodyShaper": "melody_shaper",
    "StructureEngine": "structure_engine", "SectionSpan": "structure_engine",
    "Arranger": "arranger",
    "QualityGate": "quality_gate", "QualityReport": "quality_gate",
    "RepairEngine": "repair",
    "FallbackComposer": "fallback_composer",
    "RemiDecoder": "remi_decoder",
    "QualityReportWriter": "report",
    "AudioQC": "audio_qc",
    "MusicPipeline": "pipeline", "PipelineResult": "pipeline",
    # lớp cũ (đã sửa lỗi)
    "DurationGuard": "duration_guard",
    "MidiSanitizer": "midi_sanitizer",
    "AudioStabilizer": "audio_stabilizer",
    "MusicCritic": "music_critic",
    "MP3Converter": "mp3_converter",
    "BatchReport": "batch_report",
    "CompositionPlan": "planner", "CognitivePlanner": "planner",
    "CoCreationSession": "cocreation",
    "SelfCritic": "self_critic",
    "AutoTuner": "auto_tuner",
    "PersonalIdentity": "identity", "append_identity": "identity",
    "load_history": "identity", "find_by_fingerprint": "identity",
    "MusicSpec": "spec", "IdeaParser": "spec",
    "SectionDiversityEngine": "diversity",
    "MidiTokDecoder": "decoder",
    "NoteFilter": "note_filter",
    "MelodySanitizer": "melody_sanitizer",
    "MotifEngine": "motif_engine",
    "VoiceLeading": "voice_leading",
    "ChordEngine": "chord_engine",
    "DynamicEngine": "dynamic_engine",
    "GrooveEngine": "groove_engine",
    "LayerEngine": "layer_engine",
    "ScaleMask": "scale_mask",
    "AdaptiveChunkSizer": "adaptive_chunk",
    "Composer": "composer",
    "write_midi_from_notes": "midi_writer",
    "batch_generate_and_pick": "batch_generator",
    # v19.0 / v20.0
    "ConditioningBuilder": "conditioning",
    "MusicTheoryGraph": "theory_graph",
    "ChordGuidedDecoder": "theory_graph",
    "MotifVariations": "theory_graph",
    "VirtualStyleLoRA": "mobile_runtime",
    "CheckpointQuantizer": "mobile_runtime",
    "ModelHealthCheck": "mobile_runtime",
    "SafeModeGuard": "mobile_runtime",
    "MotifMemoryStore": "memory_store",
    "SessionStore": "memory_store",
    "DeltaSyncManifest": "memory_store",
    "DashboardStore": "memory_store",
    "TwoStageGenerator": "v20_pipeline",
    "ChunkedStateCarry": "v20_pipeline",
    "AdaptiveContextTemperature": "v20_pipeline",
    "NaturalLanguageSteering": "v20_pipeline",
    "LocalizedCriticRepair": "v20_pipeline",
    "SectionAwarePrompter": "v20_pipeline",
    "SelfPlaySelector": "v20_pipeline",
    "CurriculumConfig": "v20_pipeline",
    "quick_mobile_menu": "v20_pipeline",
    # v21.0
    "MotifDNA": "motif_dna",
    "GrooveLibrary": "groove_library",
    "GROOVE_TEMPLATES": "groove_library",
    "MixAssistant": "mix_assistant",
    "PromptLibrary": "mobile_storage",
    "TrackLibrary": "mobile_storage",
    "SnapshotStore": "mobile_storage",
    "MobileAppCore": "mobile_app_core",
    "render_piano_roll_svg": "mobile_app_core",
    "detect_safe_mode": "mobile_app_core",
}

__all__ = sorted(_EXPORTS)


def __getattr__(name: str) -> Any:
    mod_name = _EXPORTS.get(name)
    if mod_name is None:
        raise AttributeError(f"module 'music_engine' has no attribute {name!r}")
    mod = importlib.import_module(f".{mod_name}", __name__)
    value = getattr(mod, name)
    globals()[name] = value
    return value


def __dir__():
    return __all__