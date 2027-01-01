package com.microai.musicstudio

import android.content.ContentValues
import android.content.Context
import android.os.Build
import android.os.Bundle
import android.os.Environment
import android.provider.MediaStore
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import kotlinx.coroutines.launch
import java.io.File

class MainActivity : ComponentActivity() {
    private val vm: MusicViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (!Python.isStarted()) {
            Python.start(AndroidPlatform(this))
        }
        setContent {
            MusicStudioScreen(vm, this)
        }
    }
}

@Composable
fun DropdownField(
    label: String,
    selected: String,
    options: List<String>,
    modifier: Modifier = Modifier,
    onSelect: (String) -> Unit,
) {
    var expanded by remember { mutableStateOf(false) }
    Box(modifier = modifier) {
        OutlinedButton(onClick = { expanded = true }, modifier = Modifier.fillMaxWidth()) {
            Text("$label: $selected", fontSize = 11.sp, maxLines = 1)
        }
        DropdownMenu(expanded = expanded, onDismissRequest = { expanded = false }) {
            options.forEach { opt ->
                DropdownMenuItem(
                    text = { Text(opt) },
                    onClick = {
                        onSelect(opt)
                        expanded = false
                    },
                )
            }
        }
    }
}

@Composable
fun MusicStudioScreen(vm: MusicViewModel, context: Context) {
    val scope = rememberCoroutineScope()
    var mood by remember { mutableStateOf("thư giãn") }
    var key by remember { mutableStateOf("C") }
    var bpm by remember { mutableStateOf(100) }
    var instrument by remember { mutableStateOf("piano") }
    var groove by remember { mutableStateOf("pop_straight") }

    val moods = listOf("thư giãn", "vui", "buồn", "sôi động", "lãng mạn", "epic", "huyền bí")
    val keys = listOf("C", "Am", "Dm", "Em", "F", "G", "Bm", "A")
    val bpms = listOf("60", "80", "100", "120", "140", "160", "180", "200")
    val instruments = listOf("piano", "epiano", "strings", "synth", "pad", "guitar", "bass", "organ")
    val grooves = listOf(
        "pop_straight", "pop_bounce", "trap", "bossa_nova", "swing_jazz",
        "shuffle_blues", "half_time", "waltz_3_4", "lofi_chill", "rock_drive",
        "edm_four_on_floor", "reggae_skank", "funk_sync", "afrobeat", "latin_son",
    )

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(Color(0xFF111111))
            .padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Text("🎵 AI Music Studio (v21.0)", color = Color.White, fontSize = 18.sp)

        // ---- Hàng chọn thông số ----
        Row(horizontalArrangement = Arrangement.spacedBy(6.dp), modifier = Modifier.fillMaxWidth()) {
            DropdownField("Mood", mood, moods, Modifier.weight(1.2f)) { mood = it }
            DropdownField("Key", key, keys, Modifier.weight(0.8f)) { key = it }
            DropdownField("BPM", bpm.toString(), bpms, Modifier.weight(0.9f)) { bpm = it.toInt() }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(6.dp), modifier = Modifier.fillMaxWidth()) {
            DropdownField("Inst", instrument, instruments, Modifier.weight(1f)) { instrument = it }
            DropdownField("Groove", groove, grooves, Modifier.weight(1.3f)) { groove = it }
        }

        // ---- Waveform ----
        if (vm.state.lastMidiPath != null) {
            AndroidView(
                factory = { ctx -> WaveformView(ctx) },
                update = { view -> view.setPcm(vm.state.lastPcm) },
                modifier = Modifier.fillMaxWidth().height(60.dp),
            )
        }

        // ---- Piano Roll (WebView SVG) ----
        if (vm.state.lastSvgPath != null) {
            AndroidView(
                factory = { ctx -> PianoRollWebView(ctx) },
                update = { web -> vm.state.lastSvgPath?.let { web.loadSvgFile(it) } },
                modifier = Modifier.fillMaxWidth().height(160.dp),
            )
        }

        // ---- 3 Nút chính ----
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
            Button(
                onClick = {
                    scope.launch {
                        vm.generateQuick(mood, key, bpm, instrument, groove, 8, context.filesDir)
                        vm.state.lastMidiPath?.let { path ->
                            MidiPlayer.play(path, MidiPlayer.sf2Path(context)) { pcm ->
                                vm.updatePcm(pcm)
                            }
                        }
                    }
                },
                enabled = !vm.state.isGenerating,
                modifier = Modifier.weight(1f),
            ) { Text(if (vm.state.isGenerating) "⏳" else "🎲 Sinh 8s") }

            Button(
                onClick = {
                    scope.launch {
                        vm.varyTrack(mood, key, bpm, instrument, groove, 8, context.filesDir)
                        vm.state.lastMidiPath?.let { path ->
                            MidiPlayer.play(path, MidiPlayer.sf2Path(context)) { pcm ->
                                vm.updatePcm(pcm)
                            }
                        }
                    }
                },
                enabled = !vm.state.isGenerating,
                modifier = Modifier.weight(1f),
            ) { Text("🔁 Biến tấu") }

            Button(
                onClick = {
                    scope.launch {
                        vm.extendTrack(mood, key, bpm, instrument, groove, 8, context.filesDir)
                    }
                },
                enabled = !vm.state.isGenerating,
                modifier = Modifier.weight(1f),
            ) { Text("⏩ Kéo dài") }
        }

        // ---- 3 Nút phụ ----
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
            OutlinedButton(
                onClick = {
                    val saved = saveToDownloads(context, vm.state.lastMidiPath)
                    vm.showInfo(if (saved) "💾 Đã lưu vào Downloads" else "⚠️ Không lưu được file")
                },
                modifier = Modifier.weight(1f),
            ) { Text("💾 Lưu") }
            OutlinedButton(
                onClick = { scope.launch { vm.loadMixInfo() } },
                modifier = Modifier.weight(1f),
            ) { Text("🎛️ Mix") }
            OutlinedButton(
                onClick = { scope.launch { vm.loadDnaInfo() } },
                modifier = Modifier.weight(1f),
            ) { Text("🧬 DNA") }
        }

        // ---- Critic score & thông tin ----
        if (vm.state.lastMidiPath != null) {
            Text(
                "🏆 Best: ${"%.0f".format(vm.state.lastScore)}/100 · ${vm.state.lastNotes} notes · ${"%.1f".format(vm.state.lastDuration)}s",
                color = Color(0xFF4CAF50),
                fontSize = 14.sp,
            )
        }
        vm.state.lastInfo?.let {
            Text(it, color = Color(0xFF90CAF9), fontSize = 12.sp)
        }
        vm.state.lastError?.let {
            Text("❌ $it", color = Color.Red, fontSize = 12.sp)
        }
    }
}

fun saveToDownloads(context: Context, midiPath: String?): Boolean {
    midiPath ?: return false
    val src = File(midiPath)
    if (!src.exists()) return false
    return try {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            val values = ContentValues().apply {
                put(MediaStore.Downloads.DISPLAY_NAME, src.name)
                put(MediaStore.Downloads.MIME_TYPE, "audio/midi")
                put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS)
                put(MediaStore.Downloads.IS_PENDING, 1)
            }
            val resolver = context.contentResolver
            val uri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values) ?: return false
            resolver.openOutputStream(uri)?.use { out ->
                src.inputStream().use { input -> input.copyTo(out) }
            } ?: return false
            values.clear()
            values.put(MediaStore.Downloads.IS_PENDING, 0)
            resolver.update(uri, values, null, null)
            true
        } else {
            val downloads = Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS)
            downloads.mkdirs()
            val dst = File(downloads, src.name)
            src.copyTo(dst, overwrite = true)
            true
        }
    } catch (_: Exception) {
        false
    }
}
