package com.microai.musicstudio

import android.content.Context
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import com.chaquo.python.PyObject
import com.chaquo.python.Python
import com.microai.musicstudio.os.DeviceGuard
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
    val usePtlModel: Boolean = false,
    val tools: StudioToolsState = StudioToolsState(),
    val lastInfo: String? = null,
    val lastError: String? = null,
)

class MusicViewModel : ViewModel() {
    private val py = Python.getInstance()
    private val mobileCore = py.getModule("music_engine.mobile_app_core")

    var state by mutableStateOf(MusicState())
        private set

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

    fun setEngineMode(context: Context, usePtl: Boolean) {
        if (!usePtl) {
            state = state.copy(
                usePtlModel = false,
                lastInfo = "Đã chọn chế độ: Python thuần",
                lastError = null,
            )
            return
        }
        if (!PtlModelBridge.isModelAssetAvailable(context)) {
            state = state.copy(
                usePtlModel = true,
                lastError = "Thiếu file music_lite_int8.ptl trong assets. Khi sinh nhạc ở chế độ này app sẽ báo lỗi thay vì tự chuyển về Python.",
            )
            return
        }
        val loaded = PtlModelBridge.ensureLoaded(context)
        if (loaded) {
            state = state.copy(
                usePtlModel = true,
                lastInfo = "Đã nạp AI Model (.ptl) — bắt buộc dùng model khi sinh nhạc",
                lastError = null,
            )
        } else {
            state = state.copy(
                usePtlModel = true,
                lastError = PtlModelBridge.getLastError() ?: "Không thể nạp file AI.ptl",
            )
        }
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

    private fun PyObject.dictFloat(vararg keys: String, default: Float = 0f): Float {
        for (k in keys) {
            val v = this.dictGet(k)
            if (v != null && v.toString() != "None") {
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
            if (v != null && v.toString() != "None") {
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
            if (v != null && v.toString() != "None") return v.toString()
        }
        return default
    }

    private fun parsePianoNotes(result: PyObject): Pair<List<PianoNote>, Float> {
        val out = mutableListOf<PianoNote>()
        var maxBeat = 16f
        try {
            val rawNotes = result.dictGet("piano_roll_notes")?.asList() ?: emptyList()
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
        // Fix for score = 0: check dict keys via callAttr("get", ...)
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
    ) {
        try {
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
                    engineMode = if (state.usePtlModel) "AI.ptl" else "Python",
                    profile = state.tools.activeProfile,
                )
            )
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
    ): MusicState = withContext(Dispatchers.Default) {
        try {
            val telemetry = DeviceGuard.snapshot(context)
            val safeDur = if (telemetry.shouldThrottle) {
                minOf(durationSec, telemetry.recommendedDurationSec)
            } else {
                durationSec
            }

            state = state.copy(
                isGenerating = true,
                lastError = null,
                lastInfo = if (telemetry.shouldThrottle) "Thermal/Pin guard: rút gọn còn ${safeDur}s" else null,
                tools = state.tools.copy(
                    batteryPct = telemetry.batteryPct,
                    isCharging = telemetry.isCharging,
                    thermalStatus = telemetry.thermalLabel,
                ),
            )

            // Khi chọn AI Model (.ptl): BẮT BUỘC sinh token thật từ model, không fallback Python
            val modelTokens: List<Int>? = if (state.usePtlModel) {
                val prompt = longArrayOf(1L, (bpm % 64).toLong(), (key.hashCode() and 0x3F).toLong())
                val ptlRes = PtlModelBridge.sampleTokensStrict(
                    context = context,
                    promptTokens = prompt,
                    maxNewTokens = 48,
                    temperature = 0.94f,
                    repPenalty = 1.20f,
                )
                if (ptlRes.error != null || ptlRes.tokens.size < 4) {
                    val msg = ptlRes.error ?: "AI.ptl trả về quá ít token (${ptlRes.tokens.size})"
                    val failed = state.copy(
                        isGenerating = false,
                        lastError = "Lỗi AI Model: $msg (Hãy kiểm tra file .ptl hoặc chuyển sang 'Python thuần')",
                    )
                    state = failed
                    return@withContext failed
                }
                ptlRes.tokens
            } else {
                null
            }

            val seedVal = modelTokens?.fold(17) { acc, tk -> (acc * 31 + tk) and 0x7FFFFFFF }
                ?: (System.currentTimeMillis() % 900000).toInt()
            val engineModeStr = if (state.usePtlModel) "ptl" else "python"

            val midiPath = File(filesDir, "output_${System.currentTimeMillis()}.mid").absolutePath
            val t = state.tools
            val result = mobileCore.callAttr(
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
                modelTokens?.toIntArray(),
                engineModeStr,
            )
            val next = parseResult(result, midiPath)
            state = next
            recordToRoom(context, midiPath, mood, key, bpm, instrument, groove, next)
            next
        } catch (e: Exception) {
            state = state.copy(isGenerating = false, lastError = "Lỗi: ${e.message ?: "Unknown"}")
            state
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
    ): MusicState = withContext(Dispatchers.Default) {
        try {
            val prev = state.lastMidiPath ?: return@withContext generateQuick(
                context, mood, key, bpm, instrument, groove, durationSec, filesDir
            )
            state = state.copy(isGenerating = true, lastError = null, lastInfo = null)
            val outPath = File(filesDir, "varied_${System.currentTimeMillis()}.mid").absolutePath
            val result = mobileCore.callAttr(
                "vary_track",
                prev, mood, key, bpm, instrument, groove, durationSec.toFloat(), outPath, variant
            )
            val next = parseResult(result, outPath)
            state = next
            recordToRoom(context, outPath, mood, key, bpm, instrument, groove, next)
            next
        } catch (e: Exception) {
            state = state.copy(isGenerating = false, lastError = "Lỗi: ${e.message ?: "Unknown"}")
            state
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
    ): MusicState = withContext(Dispatchers.Default) {
        try {
            val prev = state.lastMidiPath ?: return@withContext generateQuick(
                context, mood, key, bpm, instrument, groove, addSec, filesDir
            )
            state = state.copy(isGenerating = true, lastError = null, lastInfo = null)
            val outPath = File(filesDir, "extended_${System.currentTimeMillis()}.mid").absolutePath
            val result = mobileCore.callAttr(
                "extend_track",
                prev, mood, key, bpm, instrument, groove,
                state.lastDuration.coerceAtLeast(8f), addSec.toFloat(), outPath
            )
            val next = parseResult(result, outPath)
            state = next
            recordToRoom(context, outPath, mood, key, bpm, instrument, groove, next)
            next
        } catch (e: Exception) {
            state = state.copy(isGenerating = false, lastError = "Lỗi: ${e.message ?: "Unknown"}")
            state
        }
    }

    suspend fun loadMixInfo(): MusicState = withContext(Dispatchers.Default) {
        val midi = state.lastMidiPath ?: return@withContext state
        try {
            val summary = mobileCore.callAttr("get_mix_summary", midi)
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
            if (parsed.isNotEmpty()) {
                state = state.copy(mixTracks = parsed, lastError = null)
            }
        } catch (e: Exception) {
            state = state.copy(lastError = "Lỗi Mix: ${e.message}")
        }
        state
    }

    suspend fun loadDnaInfo(): MusicState = withContext(Dispatchers.Default) {
        val midi = state.lastMidiPath ?: return@withContext state
        try {
            val dna = mobileCore.callAttr("get_motif_dna_summary", midi)
            val fp = dna.dictString("fingerprint", default = "")
            val len = dna.dictInt("length", default = 0)
            val beats = dna.dictFloat("total_beats", default = 0f)
            val intervals = try {
                dna.dictGet("intervals")?.asList()?.map { it.toInt() } ?: emptyList()
            } catch (_: Exception) {
                emptyList()
            }
            state = state.copy(
                dnaInfo = MotifDnaUi(fp, len, beats, intervals),
                lastError = null,
            )
        } catch (e: Exception) {
            state = state.copy(lastError = "Lỗi DNA: ${e.message}")
        }
        state
    }

    suspend fun compareAB() = withContext(Dispatchers.Default) {
        val a = state.prevMidiPath ?: return@withContext
        val b = state.lastMidiPath ?: return@withContext
        try {
            val res = mobileCore.callAttr("ab_compare_tracks", a, b)
            val summary = res.dictString("summary", default = "Done")
            state = state.copy(tools = state.tools.copy(abCompareSummary = summary))
        } catch (e: Exception) {
            state = state.copy(lastError = "Lỗi A/B: ${e.message}")
        }
    }

    suspend fun diffMidi() = withContext(Dispatchers.Default) {
        val a = state.prevMidiPath ?: return@withContext
        val b = state.lastMidiPath ?: return@withContext
        try {
            val res = mobileCore.callAttr("diff_midi_tracks", a, b)
            val summary = res.dictString("summary", default = "Done")
            state = state.copy(tools = state.tools.copy(midiDiffSummary = summary))
        } catch (e: Exception) {
            state = state.copy(lastError = "Lỗi MIDI Diff: ${e.message}")
        }
    }

    suspend fun exportDashboardPng(filesDir: File) = withContext(Dispatchers.Default) {
        try {
            val out = File(filesDir, "learning_curve_${System.currentTimeMillis()}.png").absolutePath
            val path = mobileCore.callAttr("export_learning_curve_png", out).toString()
            state = state.copy(
                tools = state.tools.copy(learningCurvePath = path),
                lastInfo = "Đã xuất biểu đồ PNG",
            )
        } catch (e: Exception) {
            state = state.copy(lastError = "Lỗi xuất PNG: ${e.message}")
        }
    }

    suspend fun explainCurrentTrack(mood: String, key: String, bpm: Int, groove: String) =
        withContext(Dispatchers.Default) {
            val midi = state.lastMidiPath ?: return@withContext
            try {
                val text = mobileCore.callAttr(
                    "explain_track_decisions",
                    midi, mood, key, bpm, groove, state.tools.harmonicIntent, state.tools.emotionalArc
                ).toString()
                state = state.copy(tools = state.tools.copy(lastExplainText = text))
            } catch (e: Exception) {
                state = state.copy(lastError = "Lỗi Explain: ${e.message}")
            }
        }
}
