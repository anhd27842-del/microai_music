package com.microai.musicstudio

import android.content.Context
import android.os.Debug
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import com.chaquo.python.PyObject
import com.chaquo.python.Python
import com.microai.musicstudio.ai.OnnxRunner
import com.microai.musicstudio.assets.AssetRegistry
import com.microai.musicstudio.os.CleanupOptions
import com.microai.musicstudio.os.CleanupResult
import com.microai.musicstudio.os.CleanupScan
import com.microai.musicstudio.os.DeviceGuard
import com.microai.musicstudio.os.StorageCleaner
import com.microai.musicstudio.os.StudioDatabase
import com.microai.musicstudio.os.TrackEntity
import com.microai.musicstudio.ui.StudioColors
import com.microai.musicstudio.ui.components.PianoNote
import com.microai.musicstudio.ui.sheets.MixTrackUi
import com.microai.musicstudio.ui.sheets.MotifDnaUi
import com.microai.musicstudio.ui.sheets.StudioToolsState
import com.microai.musicstudio.ui.sheets.defaultMixTracks
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File

data class MusicState(
    val isGenerating: Boolean = false,
    val lastMidiPath: String? = null,
    val prevMidiPath: String? = null,
    val lastPcm: ShortArray? = null,
    val lastScore: Float = 0f,
    val lastNotes: Int = 0,
    val lastDuration: Float = 0f,
    val totalBeats: Float = 16f,
    val pianoNotes: List<PianoNote> = emptyList(),
    val mixTracks: List<MixTrackUi> = defaultMixTracks(),
    val dnaInfo: MotifDnaUi = MotifDnaUi(),
    val useAiModel: Boolean = false,
    val selectedModelPath: String? = null,
    val selectedSf2Path: String? = null,
    val maxNewTokens: Int = 128,
    val tools: StudioToolsState = StudioToolsState(),
    val lastInfo: String? = null,
    val lastError: String? = null,
)

data class RamReleaseResult(
    val freedBytes: Long,
    val heapUsedBytes: Long,
    val heapMaxBytes: Long,
)

class MusicViewModel : ViewModel() {
    private val py = Python.getInstance()
    private val mobileCore = py.getModule("music_engine.mobile_app_core")

    var state by mutableStateOf(MusicState())
        private set

    private fun prefs(context: Context) =
        context.applicationContext.getSharedPreferences("microai_prefs", Context.MODE_PRIVATE)

    /** Khôi phục cài đặt đã lưu (model/SF2 đã chọn, token limit, engine mode). */
    fun restoreSettings(context: Context) {
        val p = prefs(context)
        val savedModel = p.getString("selected_model", null)
            ?.takeIf { AssetRegistry.isValidModelFile(File(it)) }
        val savedSf2 = p.getString("selected_sf2", null)
            ?.takeIf { AssetRegistry.isValidSoundfontFile(File(it)) }
        val tokens = p.getInt("max_new_tokens", 128).coerceIn(16, 2048)
        val useAi = p.getBoolean("use_ai_model", false)
        state = state.copy(
            useAiModel = useAi,
            selectedModelPath = savedModel,
            selectedSf2Path = savedSf2,
            maxNewTokens = tokens,
        )
    }

    /** Đường dẫn model ONNX đang dùng: model người dùng chọn, hoặc preset mặc định. */
    fun resolvedModelFile(context: Context): File {
        val selected = state.selectedModelPath?.let { File(it) }
        if (selected != null && AssetRegistry.isValidModelFile(selected)) return selected
        return File(AssetRegistry.defaultModelPath(context))
    }

    /** Đường dẫn SF2 đang dùng (nếu file tồn tại), ngược lại null. */
    fun sf2Path(context: Context): String? {
        val selected = state.selectedSf2Path?.let { File(it) }
        if (selected != null && AssetRegistry.isValidSoundfontFile(selected)) return selected.absolutePath
        val default = File(AssetRegistry.defaultSf2Path(context))
        if (AssetRegistry.isValidSoundfontFile(default)) return default.absolutePath
        return null
    }

    fun selectModel(context: Context, path: String) {
        val file = File(path)
        if (!AssetRegistry.isValidModelFile(file)) {
            state = state.copy(lastError = "File model không hợp lệ hoặc sai kích thước: ${file.name}")
            return
        }
        prefs(context).edit().putString("selected_model", file.absolutePath).apply()
        state = state.copy(
            selectedModelPath = file.absolutePath,
            lastInfo = "Đã chọn model: ${file.name}",
            lastError = null,
        )
    }

    fun selectSf2(context: Context, path: String) {
        val file = File(path)
        if (!AssetRegistry.isValidSoundfontFile(file)) {
            state = state.copy(lastError = "File SoundFont không hợp lệ hoặc sai kích thước: ${file.name}")
            return
        }
        prefs(context).edit().putString("selected_sf2", file.absolutePath).apply()
        state = state.copy(
            selectedSf2Path = file.absolutePath,
            lastInfo = "Đã chọn SoundFont: ${file.name}",
            lastError = null,
        )
    }

    fun setMaxNewTokens(context: Context, value: Int) {
        val clamped = value.coerceIn(16, 2048)
        prefs(context).edit().putInt("max_new_tokens", clamped).apply()
        state = state.copy(maxNewTokens = clamped)
    }

    fun refreshModel(context: Context) {
        OnnxRunner.clearCache()
        val model = resolvedModelFile(context)
        val ok = AssetRegistry.isValidModelFile(model)
        state = state.copy(
            lastInfo = if (ok) "Model ONNX đã sẵn sàng: ${model.name}" else "Chưa có model ONNX — hãy tải trong Trạm tài nguyên",
            lastError = if (ok) null else "Chưa có model ONNX",
        )
    }

    fun updatePcm(pcm: ShortArray?) {
        state = state.copy(lastPcm = pcm)
    }

    fun showInfo(message: String) {
        state = state.copy(lastInfo = message, lastError = null)
    }

    fun showError(message: String) {
        state = state.copy(lastError = message, lastInfo = null)
    }

    fun clearError() {
        state = state.copy(lastError = null)
    }

    fun clearInfo() {
        state = state.copy(lastInfo = null)
    }

    fun updateTools(tools: StudioToolsState) {
        state = state.copy(tools = tools)
    }

    fun updateDeviceTelemetry(batteryPct: Int?, isCharging: Boolean, thermalLabel: String) {
        state = state.copy(
            tools = state.tools.copy(
                batteryPct = batteryPct,
                isCharging = isCharging,
                thermalStatus = thermalLabel,
            )
        )
    }

    fun setEngineMode(context: Context, useAi: Boolean) {
        prefs(context).edit().putBoolean("use_ai_model", useAi).apply()
        if (!useAi) {
            state = state.copy(
                useAiModel = false,
                lastInfo = "Đã chọn chế độ: Python thuần",
                lastError = null,
            )
            return
        }
        val model = resolvedModelFile(context)
        val modelOk = AssetRegistry.isValidModelFile(model)
        state = state.copy(
            useAiModel = true,
            lastInfo = if (modelOk) "Đã chọn AI Model (ONNX)" else null,
            lastError = if (modelOk) null else "Chưa có model ONNX. Hãy mở Trạm tài nguyên 📦 để tải model trước khi sinh nhạc.",
        )
    }

    fun updateTrackVolume(name: String, vol: Int) {
        state = state.copy(
            mixTracks = state.mixTracks.map { if (it.name.equals(name, true)) it.copy(volume = vol) else it }
        )
    }

    fun updateTrackPan(name: String, pan: Int) {
        state = state.copy(
            mixTracks = state.mixTracks.map { if (it.name.equals(name, true)) it.copy(pan = pan) else it }
        )
    }

    private suspend fun updateState(block: (MusicState) -> MusicState): MusicState {
        return withContext(Dispatchers.Main.immediate) {
            val next = block(state)
            state = next
            next
        }
    }

    /**
     * Reads a key from a Python dict safely in Chaquopy.
     * NOTE: `PyObject.get(key)` accesses an *attribute*, NOT a dict key!
     * Always use `callAttr("get", key)` for Python dicts.
     */
    private fun PyObject.dictGet(key: String): PyObject? {
        return try {
            this.callAttr("get", key)
        } catch (_: Exception) {
            null
        }
    }

    private fun PyObject.isNone(): Boolean {
        return try {
            this.toString() == "None"
        } catch (_: Exception) {
            true
        }
    }

    private fun PyObject.dictFloat(vararg keys: String, default: Float = 0f): Float {
        for (k in keys) {
            val v = this.dictGet(k)
            if (v != null && !v.isNone()) {
                try {
                    return v.toFloat()
                } catch (_: Exception) {
                    v.toString().toFloatOrNull()?.let { return it }
                }
            }
        }
        return default
    }

    private fun PyObject.dictInt(vararg keys: String, default: Int = 0): Int {
        for (k in keys) {
            val v = this.dictGet(k)
            if (v != null && !v.isNone()) {
                try {
                    return v.toInt()
                } catch (_: Exception) {
                    v.toString().toIntOrNull()?.let { return it }
                }
            }
        }
        return default
    }

    private fun PyObject.dictString(vararg keys: String, default: String = ""): String {
        for (k in keys) {
            val v = this.dictGet(k)
            if (v != null && !v.isNone()) return v.toString()
        }
        return default
    }

    private fun parsePianoNotes(result: PyObject): Pair<List<PianoNote>, Float> {
        val out = mutableListOf<PianoNote>()
        var maxBeat = 16f
        try {
            val rawObj = result.dictGet("piano_roll_notes")
            val rawNotes: List<PyObject> = if (rawObj != null && !rawObj.isNone()) {
                rawObj.asList()
            } else {
                emptyList()
            }
            for (item in rawNotes) {
                val s = item.dictFloat("s", "start")
                val d = item.dictFloat("d", "duration", default = 0.5f)
                val p = item.dictInt("p", "pitch", default = 60)
                val v = item.dictInt("v", "velocity", default = 80)
                val tr = item.dictString("t", "track", default = "melody")
                val drum = item.dictString("drum", default = "false").equals("true", true) ||
                    item.dictString("drum", default = "0") == "1"
                out.add(PianoNote(s, d, p, v, tr, drum))
                if (s + d > maxBeat) maxBeat = s + d
            }
        } catch (_: Exception) {
            // Keep empty list safely
        }
        val beatsFromPy = result.dictFloat("total_beats", default = maxBeat)
        return out to maxOf(8f, beatsFromPy, maxBeat)
    }

    private fun parseResult(result: PyObject, midiPath: String): MusicState {
        val score = result.dictFloat("score", "critic_score", "best_score", default = 0f)
        val notes = result.dictInt("notes", "n_notes", default = 0)
        val dur = result.dictFloat("duration", "length_sec", default = 0f)
        val (pianoNotes, totalBeats) = parsePianoNotes(result)
        val explain = result.dictString("explain", default = "").ifBlank { null }

        return state.copy(
            isGenerating = false,
            prevMidiPath = state.lastMidiPath,
            lastMidiPath = midiPath,
            lastScore = score,
            lastNotes = notes,
            lastDuration = dur,
            totalBeats = totalBeats,
            pianoNotes = pianoNotes,
            tools = state.tools.copy(lastExplainText = explain ?: state.tools.lastExplainText),
            lastError = null,
        )
    }

    private suspend fun recordToRoom(
        context: Context,
        midiPath: String,
        mood: String,
        key: String,
        bpm: Int,
        instrument: String,
        groove: String,
        st: MusicState,
        engineMode: String = if (st.useAiModel) "AI.onnx" else "Python",
    ) {
        try {
            withContext(Dispatchers.IO) {
                StudioDatabase.get(context).trackDao().insert(
                    TrackEntity(
                        midiPath = midiPath,
                        mood = mood,
                        keyName = key,
                        bpm = bpm,
                        instrument = instrument,
                        groove = groove,
                        score = st.lastScore,
                        notes = st.lastNotes,
                        durationSec = st.lastDuration,
                        engineMode = engineMode,
                        profile = st.tools.activeProfile,
                    )
                )
            }
        } catch (_: Exception) {
            // Non-fatal if DB write fails in constrained test environment
        }
    }

    suspend fun generateQuick(
        context: Context,
        mood: String,
        key: String,
        bpm: Int,
        instrument: String,
        groove: String,
        durationSec: Int = 8,
        filesDir: File,
    ): MusicState {
        if (state.useAiModel) {
            return generateQuickAi(context, mood, key, bpm, instrument, groove, durationSec, filesDir)
        }
        return try {
            val telemetry = withContext(Dispatchers.IO) { DeviceGuard.snapshot(context) }
            val safeDur = if (telemetry.shouldThrottle) {
                minOf(durationSec, telemetry.recommendedDurationSec)
            } else {
                durationSec
            }

            updateState {
                it.copy(
                    isGenerating = true,
                    lastError = null,
                    lastInfo = if (telemetry.shouldThrottle) "Thermal/Pin guard: rút gọn còn ${safeDur}s" else null,
                    tools = it.tools.copy(
                        batteryPct = telemetry.batteryPct,
                        isCharging = telemetry.isCharging,
                        thermalStatus = telemetry.thermalLabel,
                    ),
                )
            }

            val seedVal = (System.currentTimeMillis() % 900000).toInt()
            val midiPath = File(filesDir, "output_${System.currentTimeMillis()}.mid").absolutePath
            val t = state.tools
            val result = withContext(Dispatchers.Default) {
                mobileCore.callAttr(
                    "generate_quick_studio",
                    mood, key, bpm, instrument, groove, safeDur.toFloat(), midiPath,
                    seedVal,
                    t.harmonicIntent,
                    t.emotionalArc,
                    t.counterpointEnabled,
                    t.vocalGuideEnabled,
                    t.coverStyle,
                    t.ambientMode,
                    t.loopStingerMode,
                    t.lyricsText,
                    t.explainWhyMode,
                    null,
                    "python",
                )
            }
            val next = updateState { parseResult(result, midiPath) }
            recordToRoom(context, midiPath, mood, key, bpm, instrument, groove, next)
            next
        } catch (e: Exception) {
            updateState { it.copy(isGenerating = false, lastError = "Lỗi: ${e.message ?: "Unknown"}") }
        }
    }

    /**
     * Sinh nhạc bằng AI Model ONNX thật (music_int8_balanced.onnx).
     * Luồng: OnnxRunner.load (cache) → buildPrompt → generate → model_tokens
     * → generate_quick_studio(..., engine_mode="onnx").
     */
    suspend fun generateQuickAi(
        context: Context,
        mood: String,
        key: String,
        bpm: Int,
        instrument: String,
        groove: String,
        durationSec: Int = 8,
        filesDir: File,
    ): MusicState {
        return try {
            val telemetry = withContext(Dispatchers.IO) { DeviceGuard.snapshot(context) }
            val safeDur = if (telemetry.shouldThrottle) {
                minOf(durationSec, telemetry.recommendedDurationSec)
            } else {
                durationSec
            }
            updateState {
                it.copy(
                    isGenerating = true,
                    lastError = null,
                    lastInfo = if (telemetry.shouldThrottle) "Thermal/Pin guard: rút gọn còn ${safeDur}s" else null,
                    tools = it.tools.copy(
                        batteryPct = telemetry.batteryPct,
                        isCharging = telemetry.isCharging,
                        thermalStatus = telemetry.thermalLabel,
                    ),
                )
            }

            val modelFile = resolvedModelFile(context)
            if (!AssetRegistry.isValidModelFile(modelFile)) {
                return updateState {
                    it.copy(
                        isGenerating = false,
                        lastError = "Chưa có file AI model (music_int8_balanced.onnx). Hãy mở Trạm tài nguyên 📦 để tải model trước khi sinh nhạc.",
                    )
                }
            }

            val runner = withContext(Dispatchers.Default) {
                OnnxRunner.load(context, modelFile)
            } ?: return updateState {
                it.copy(
                    isGenerating = false,
                    lastError = "Không thể nạp model ONNX. File có thể bị hỏng hoặc không tương thích.",
                )
            }

            val tokenLimit = state.maxNewTokens.coerceIn(16, 2048)
            val tokens = withContext(Dispatchers.Default) {
                val prompt = runner.buildPrompt(mood, key, bpm, instrument)
                val promptIds = runner.tokenize(prompt)
                runner.generate(
                    promptIds = promptIds,
                    maxNewTokens = tokenLimit,
                    temperature = 1.0f,
                    topK = 40,
                )
            }

            if (tokens.size < 4) {
                return updateState {
                    it.copy(
                        isGenerating = false,
                        lastError = "Model ONNX trả về quá ít token (${tokens.size}). Hãy thử lại hoặc chọn 'Python thuần'.",
                    )
                }
            }

            val seedVal = tokens.fold(17) { acc, tk -> (acc * 31 + tk) and 0x7FFFFFFF }
            val midiPath = File(filesDir, "ai_output_${System.currentTimeMillis()}.mid").absolutePath
            val t = state.tools
            val result = withContext(Dispatchers.Default) {
                mobileCore.callAttr(
                    "generate_quick_studio",
                    mood, key, bpm, instrument, groove, safeDur.toFloat(), midiPath,
                    seedVal,
                    t.harmonicIntent,
                    t.emotionalArc,
                    t.counterpointEnabled,
                    t.vocalGuideEnabled,
                    t.coverStyle,
                    t.ambientMode,
                    t.loopStingerMode,
                    t.lyricsText,
                    t.explainWhyMode,
                    tokens.joinToString(","),
                    "onnx",
                )
            }
            val next = updateState { parseResult(result, midiPath) }
            recordToRoom(context, midiPath, mood, key, bpm, instrument, groove, next, engineMode = "AI.onnx")
            next
        } catch (e: Exception) {
            updateState { it.copy(isGenerating = false, lastError = "Lỗi AI ONNX: ${e.message ?: "Unknown"}") }
        }
    }

    suspend fun varyTrack(
        context: Context,
        mood: String,
        key: String,
        bpm: Int,
        instrument: String,
        groove: String,
        durationSec: Int = 8,
        filesDir: File,
        variant: String = "invert",
    ): MusicState {
        val prev = state.lastMidiPath ?: return generateQuick(
            context, mood, key, bpm, instrument, groove, durationSec, filesDir
        )
        return try {
            updateState { it.copy(isGenerating = true, lastError = null, lastInfo = null) }
            val outPath = File(filesDir, "varied_${System.currentTimeMillis()}.mid").absolutePath
            val result = withContext(Dispatchers.Default) {
                mobileCore.callAttr(
                    "vary_track",
                    prev, mood, key, bpm, instrument, groove, durationSec.toFloat(), outPath, variant
                )
            }
            val next = updateState { parseResult(result, outPath) }
            recordToRoom(context, outPath, mood, key, bpm, instrument, groove, next)
            next
        } catch (e: Exception) {
            updateState { it.copy(isGenerating = false, lastError = "Lỗi: ${e.message ?: "Unknown"}") }
        }
    }

    suspend fun extendTrack(
        context: Context,
        mood: String,
        key: String,
        bpm: Int,
        instrument: String,
        groove: String,
        addSec: Int = 8,
        filesDir: File,
    ): MusicState {
        val prev = state.lastMidiPath ?: return generateQuick(
            context, mood, key, bpm, instrument, groove, addSec, filesDir
        )
        return try {
            updateState { it.copy(isGenerating = true, lastError = null, lastInfo = null) }
            val outPath = File(filesDir, "extended_${System.currentTimeMillis()}.mid").absolutePath
            val lastDuration = state.lastDuration.coerceAtLeast(8f)
            val result = withContext(Dispatchers.Default) {
                mobileCore.callAttr(
                    "extend_track",
                    prev, mood, key, bpm, instrument, groove,
                    lastDuration, addSec.toFloat(), outPath
                )
            }
            val next = updateState { parseResult(result, outPath) }
            recordToRoom(context, outPath, mood, key, bpm, instrument, groove, next)
            next
        } catch (e: Exception) {
            updateState { it.copy(isGenerating = false, lastError = "Lỗi: ${e.message ?: "Unknown"}") }
        }
    }

    /** Ghi thiết lập Volume/Pan hiện tại vào file MIDI (CC7/CC10) để phát và xuất WAV phản ánh đúng. */
    suspend fun applyMixSettings() {
        val midi = state.lastMidiPath ?: return
        val tracks = state.mixTracks
        if (tracks.isEmpty()) return
        val vols = tracks.joinToString(",") { "${it.name}:${it.volume}" }
        val pans = tracks.joinToString(",") { "${it.name}:${it.pan}" }
        try {
            val ok = withContext(Dispatchers.Default) {
                mobileCore.callAttr("apply_mix_controls", midi, vols, pans).toString().equals("True", ignoreCase = true)
            }
            if (ok) {
                updateState { it.copy(lastInfo = "Đã áp dụng thiết lập Mixer vào MIDI") }
            }
        } catch (e: Exception) {
            updateState { it.copy(lastError = "Lỗi áp dụng Mixer: ${e.message ?: "Unknown"}") }
        }
    }

    suspend fun loadMixInfo(): MusicState {
        val midi = state.lastMidiPath ?: return state
        return try {
            val summary = withContext(Dispatchers.Default) {
                mobileCore.callAttr("get_mix_summary", midi)
            }
            val list = summary.asList()
            val parsed = list.map { m ->
                val name = m.dictString("track", default = "Track")
                val vol = m.dictInt("volume_cc7", default = 96)
                val pan = m.dictInt("pan_cc10", default = 64)
                val n = m.dictInt("notes", default = 0)
                val col = when (name.lowercase()) {
                    "melody" -> StudioColors.TrackMelody
                    "vocalguide" -> StudioColors.TrackVocalGuide
                    "counter" -> StudioColors.TrackCounter
                    "comp" -> StudioColors.TrackComp
                    "bass" -> StudioColors.TrackBass
                    "arp" -> StudioColors.TrackArp
                    "pad" -> StudioColors.TrackPad
                    "drums" -> StudioColors.TrackDrum
                    else -> StudioColors.Primary
                }
                MixTrackUi(name.replaceFirstChar { it.uppercase() }, vol, pan, n, col)
            }
            updateState { st ->
                if (parsed.isNotEmpty()) st.copy(mixTracks = parsed, lastError = null) else st
            }
        } catch (e: Exception) {
            updateState { it.copy(lastError = "Lỗi Mix: ${e.message}") }
        }
    }

    suspend fun loadDnaInfo(): MusicState {
        val midi = state.lastMidiPath ?: return state
        return try {
            val dna = withContext(Dispatchers.Default) {
                mobileCore.callAttr("get_motif_dna_summary", midi)
            }
            val fp = dna.dictString("fingerprint", default = "")
            val len = dna.dictInt("length", default = 0)
            val beats = dna.dictFloat("total_beats", default = 0f)
            val intervals = try {
                val raw = dna.dictGet("intervals")
                if (raw != null && !raw.isNone()) raw.asList().map { it.toInt() } else emptyList()
            } catch (_: Exception) {
                emptyList()
            }
            updateState {
                it.copy(
                    dnaInfo = MotifDnaUi(fp, len, beats, intervals),
                    lastError = null,
                )
            }
        } catch (e: Exception) {
            updateState { it.copy(lastError = "Lỗi DNA: ${e.message}") }
        }
    }

    suspend fun compareAB() {
        val a = state.prevMidiPath ?: return
        val b = state.lastMidiPath ?: return
        try {
            val res = withContext(Dispatchers.Default) {
                mobileCore.callAttr("ab_compare_tracks", a, b)
            }
            val summary = res.dictString("summary", default = "Done")
            updateState { it.copy(tools = it.tools.copy(abCompareSummary = summary)) }
        } catch (e: Exception) {
            updateState { it.copy(lastError = "Lỗi A/B: ${e.message}") }
        }
    }

    suspend fun diffMidi() {
        val a = state.prevMidiPath ?: return
        val b = state.lastMidiPath ?: return
        try {
            val res = withContext(Dispatchers.Default) {
                mobileCore.callAttr("diff_midi_tracks", a, b)
            }
            val summary = res.dictString("summary", default = "Done")
            updateState { it.copy(tools = it.tools.copy(midiDiffSummary = summary)) }
        } catch (e: Exception) {
            updateState { it.copy(lastError = "Lỗi MIDI Diff: ${e.message}") }
        }
    }

    // ---------------- Dọn dẹp dữ liệu rác / RAM / tài nguyên ----------------

    private fun cleanupKeepPaths(): Set<String> {
        val keep = mutableSetOf<String>()
        state.lastMidiPath?.let { keep.add(File(it).absolutePath) }
        state.prevMidiPath?.let { keep.add(File(it).absolutePath) }
        state.tools.learningCurvePath?.let { keep.add(File(it).absolutePath) }
        return keep
    }

    /** Quét dung lượng cache, file tạm, model/SF2 để hiển thị trong Cài đặt. */
    suspend fun scanCleanup(context: Context): CleanupScan {
        return StorageCleaner.scan(context, cleanupKeepPaths())
    }

    /**
     * Dọn rác (cache, .part, MIDI/PNG cũ) và tuỳ chọn xoá model ONNX / SoundFont.
     * Sau khi xoá sẽ tự bỏ chọn file đã mất, đóng cache ONNX và dừng phát nhạc nếu cần.
     */
    suspend fun runCleanup(context: Context, options: CleanupOptions): CleanupResult {
        if (state.isGenerating && (options.cleanModels || options.cleanSoundfonts)) {
            return CleanupResult(
                errorMessage = "Đang tạo nhạc. Hãy đợi hoàn tất rồi mới xoá model/SF2 (có thể dọn rác cache ngay).",
            )
        }
        if (options.cleanSoundfonts) MidiPlayer.stop()
        if (options.cleanModels) OnnxRunner.clearCache()

        val result = StorageCleaner.clean(context, options, cleanupKeepPaths())

        updateState { st ->
            val p = prefs(context)
            var updated = st

            val selectedModel = updated.selectedModelPath?.let { File(it) }
            if (selectedModel != null && !AssetRegistry.isValidModelFile(selectedModel)) {
                p.edit().remove("selected_model").apply()
                updated = updated.copy(selectedModelPath = null)
            }
            val defaultModel = File(AssetRegistry.defaultModelPath(context))
            val hasModel = updated.selectedModelPath?.let { AssetRegistry.isValidModelFile(File(it)) } == true ||
                AssetRegistry.isValidModelFile(defaultModel)
            if (!hasModel && updated.useAiModel) {
                p.edit().putBoolean("use_ai_model", false).apply()
                updated = updated.copy(useAiModel = false)
            }

            val selectedSf2 = updated.selectedSf2Path?.let { File(it) }
            if (selectedSf2 != null && !AssetRegistry.isValidSoundfontFile(selectedSf2)) {
                p.edit().remove("selected_sf2").apply()
                updated = updated.copy(selectedSf2Path = null)
            }
            val curvePath = updated.tools.learningCurvePath
            if (!curvePath.isNullOrBlank() && !File(curvePath).isFile) {
                updated = updated.copy(tools = updated.tools.copy(learningCurvePath = null))
            }
            updated
        }
        return result
    }

    /**
     * Giải phóng RAM có thể thu hồi: dừng phát, đóng session ONNX đang cache,
     * bỏ PCM/piano roll đang giữ trong state và gọi GC. Lần sinh nhạc sau tự nạp lại model.
     */
    suspend fun releaseRam(): RamReleaseResult {
        val runtime = Runtime.getRuntime()
        fun usedBytes(): Long {
            val javaUsed = runtime.totalMemory() - runtime.freeMemory()
            val nativeUsed = try {
                Debug.getNativeHeapAllocatedSize()
            } catch (_: Throwable) {
                0L
            }
            return javaUsed + nativeUsed
        }

        val before = withContext(Dispatchers.Default) { usedBytes() }
        val canClearModelCache = !state.isGenerating
        withContext(Dispatchers.Default) {
            MidiPlayer.stop()
            if (canClearModelCache) OnnxRunner.clearCache()
        }
        updateState {
            it.copy(
                lastPcm = null,
                pianoNotes = emptyList(),
            )
        }
        val after = withContext(Dispatchers.Default) {
            System.gc()
            System.runFinalization()
            System.gc()
            usedBytes()
        }
        val heapUsed = runtime.totalMemory() - runtime.freeMemory()
        return RamReleaseResult(
            freedBytes = (before - after).coerceAtLeast(0L),
            heapUsedBytes = heapUsed.coerceAtLeast(0L),
            heapMaxBytes = runtime.maxMemory(),
        )
    }

    suspend fun exportDashboardPng(filesDir: File) {
        try {
            val out = File(filesDir, "learning_curve_${System.currentTimeMillis()}.png").absolutePath
            val path = withContext(Dispatchers.Default) {
                mobileCore.callAttr("export_learning_curve_png", out).toString()
            }
            updateState {
                it.copy(
                    tools = it.tools.copy(learningCurvePath = path),
                    lastInfo = "Đã xuất biểu đồ PNG",
                )
            }
        } catch (e: Exception) {
            updateState { it.copy(lastError = "Lỗi xuất PNG: ${e.message}") }
        }
    }

    suspend fun explainCurrentTrack(mood: String, key: String, bpm: Int, groove: String) {
        val midi = state.lastMidiPath ?: return
        try {
            val harmonicIntent = state.tools.harmonicIntent
            val emotionalArc = state.tools.emotionalArc
            val text = withContext(Dispatchers.Default) {
                mobileCore.callAttr(
                    "explain_track_decisions",
                    midi, mood, key, bpm, groove, harmonicIntent, emotionalArc
                ).toString()
            }
            updateState { it.copy(tools = it.tools.copy(lastExplainText = text)) }
        } catch (e: Exception) {
            updateState { it.copy(lastError = "Lỗi Explain: ${e.message}") }
        }
    }
}
