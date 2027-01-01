package com.microai.musicstudio

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import com.chaquo.python.PyObject
import com.chaquo.python.Python
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File

data class MusicState(
    val isGenerating: Boolean = false,
    val lastMidiPath: String? = null,
    val lastSvgPath: String? = null,
    val lastPcm: ShortArray? = null,
    val lastScore: Float = 0f,
    val lastNotes: Int = 0,
    val lastDuration: Float = 0f,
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

    private fun parseResult(result: PyObject, midiPath: String, filesDir: File): MusicState {
        val score = result.get("score")?.toFloat() ?: 0f
        val notes = result.get("notes")?.toInt() ?: 0
        val dur = result.get("duration")?.toFloat() ?: 0f
        val svg = result.get("piano_roll_svg")?.toString() ?: ""

        val svgPath = File(filesDir, "piano_roll.html").apply {
            writeText("<html><body style='background:#111;margin:0;padding:0'>$svg</body></html>")
        }.absolutePath

        return state.copy(
            isGenerating = false,
            lastMidiPath = midiPath,
            lastSvgPath = svgPath,
            lastScore = score,
            lastNotes = notes,
            lastDuration = dur,
            lastError = null,
        )
    }

    suspend fun generateQuick(
        mood: String,
        key: String,
        bpm: Int,
        instrument: String,
        groove: String,
        durationSec: Int = 8,
        filesDir: File,
    ): MusicState = withContext(Dispatchers.Default) {
        try {
            state = state.copy(isGenerating = true, lastError = null, lastInfo = null)
            val midiPath = File(filesDir, "output_${System.currentTimeMillis()}.mid").absolutePath
            val result = mobileCore.callAttr(
                "generate_quick",
                mood, key, bpm, instrument, groove, durationSec.toFloat(), midiPath
            )
            state = parseResult(result, midiPath, filesDir)
            state
        } catch (e: Exception) {
            state = state.copy(isGenerating = false, lastError = e.message)
            state
        }
    }

    suspend fun varyTrack(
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
                mood, key, bpm, instrument, groove, durationSec, filesDir
            )
            state = state.copy(isGenerating = true, lastError = null, lastInfo = null)
            val outPath = File(filesDir, "varied_${System.currentTimeMillis()}.mid").absolutePath
            val result = mobileCore.callAttr(
                "vary_track",
                prev, mood, key, bpm, instrument, groove, durationSec.toFloat(), outPath, variant
            )
            state = parseResult(result, outPath, filesDir)
            state
        } catch (e: Exception) {
            state = state.copy(isGenerating = false, lastError = e.message)
            state
        }
    }

    suspend fun extendTrack(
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
                mood, key, bpm, instrument, groove, addSec, filesDir
            )
            state = state.copy(isGenerating = true, lastError = null, lastInfo = null)
            val outPath = File(filesDir, "extended_${System.currentTimeMillis()}.mid").absolutePath
            val result = mobileCore.callAttr(
                "extend_track",
                prev, mood, key, bpm, instrument, groove,
                state.lastDuration.coerceAtLeast(8f), addSec.toFloat(), outPath
            )
            state = parseResult(result, outPath, filesDir)
            state
        } catch (e: Exception) {
            state = state.copy(isGenerating = false, lastError = e.message)
            state
        }
    }

    suspend fun loadMixInfo(): MusicState = withContext(Dispatchers.Default) {
        val midi = state.lastMidiPath ?: return@withContext state
        try {
            val summary = mobileCore.callAttr("get_mix_summary", midi)
            val n = summary.asList().size
            val parts = mutableListOf<String>()
            for (i in 0 until n) {
                val m = summary.callAttr("__getitem__", i)
                val track = m.get("track")?.toString() ?: "?"
                val vol = m.get("volume_cc7")?.toString() ?: "?"
                val pan = m.get("pan_cc10")?.toString() ?: "?"
                parts.add("$track: V$vol/P$pan")
            }
            val text = parts.joinToString(" · ")
            state = state.copy(lastInfo = "🎛️ $text", lastError = null)
        } catch (e: Exception) {
            state = state.copy(lastError = e.message)
        }
        state
    }

    suspend fun loadDnaInfo(): MusicState = withContext(Dispatchers.Default) {
        val midi = state.lastMidiPath ?: return@withContext state
        try {
            val dna = mobileCore.callAttr("get_motif_dna_summary", midi)
            val fp = dna.get("fingerprint")?.toString() ?: "?"
            val len = dna.get("length")?.toString() ?: "?"
            val inter = dna.get("intervals")?.toString() ?: "?"
            state = state.copy(
                lastInfo = "🧬 DNA fp=$fp · len=$len · intervals=$inter",
                lastError = null,
            )
        } catch (e: Exception) {
            state = state.copy(lastError = e.message)
        }
        state
    }
}
