package com.microai.musicstudio.ui

import android.content.Context
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Snackbar
import androidx.compose.material3.SnackbarDuration
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.microai.musicstudio.MidiPlayer
import com.microai.musicstudio.MusicViewModel
import com.microai.musicstudio.os.DeviceGuard
import com.microai.musicstudio.os.GenerationWorker
import com.microai.musicstudio.os.ShareHelper
import com.microai.musicstudio.saveToDownloads
import com.microai.musicstudio.ui.components.ActionButtonsGrid
import com.microai.musicstudio.ui.components.CriticBar
import com.microai.musicstudio.ui.components.ParamChipsGrid
import com.microai.musicstudio.ui.components.PianoRollCanvas
import com.microai.musicstudio.ui.components.StudioTopBar
import com.microai.musicstudio.ui.components.WaveformCard
import com.microai.musicstudio.ui.sheets.DnaSheet
import com.microai.musicstudio.ui.sheets.MixSheet
import com.microai.musicstudio.ui.sheets.StudioFeaturesSheet
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/**
 * Dark Studio Pro main screen (1 screen, 1 hand, 3 tiers).
 * Includes SnackbarHost (4s auto-dismiss) and ModalBottomSheets for Mix, DNA, and Studio Lab.
 */
@Composable
fun StudioScreen(
    vm: MusicViewModel,
    context: Context,
) {
    val scope = rememberCoroutineScope()
    val snackbarHostState = remember { SnackbarHostState() }

    var mood by remember { mutableStateOf("thư giãn") }
    var key by remember { mutableStateOf("C") }
    var bpm by remember { mutableIntStateOf(100) }
    var instrument by remember { mutableStateOf("piano") }
    var groove by remember { mutableStateOf("pop_straight") }

    var showMixSheet by remember { mutableStateOf(false) }
    var showDnaSheet by remember { mutableStateOf(false) }
    var showToolsSheet by remember { mutableStateOf(false) }

    var isPlaying by remember { mutableStateOf(false) }
    var playProgress by remember { mutableFloatStateOf(0f) }

    val moods = listOf("thư giãn", "vui", "buồn", "sôi động", "lãng mạn", "epic", "huyền bí")
    val keys = listOf("C", "Am", "Dm", "Em", "F", "G", "Bm", "A")
    val bpms = listOf("60", "80", "100", "120", "140", "160", "180", "200")
    val instruments = listOf("piano", "epiano", "strings", "synth", "pad", "guitar", "bass", "organ")
    val grooves = listOf(
        "pop_straight", "pop_bounce", "trap", "bossa_nova", "swing_jazz",
        "shuffle_blues", "half_time", "waltz_3_4", "lofi_chill", "rock_drive",
        "edm_four_on_floor", "reggae_skank", "funk_sync", "afrobeat", "latin_son",
    )

    // Refresh OS telemetry (battery + thermal) when opening Tools sheet
    LaunchedEffect(showToolsSheet) {
        if (showToolsSheet) {
            val snap = DeviceGuard.snapshot(context)
            vm.updateDeviceTelemetry(snap.batteryPct, snap.isCharging, snap.thermalLabel)
        }
    }

    // Playhead ticker synchronized with audio duration
    LaunchedEffect(isPlaying, vm.state.lastDuration) {
        if (isPlaying) {
            val totalMs = ((vm.state.lastDuration.coerceAtLeast(1f)) * 1000f).toLong()
            val start = System.currentTimeMillis()
            while (isPlaying) {
                val elapsed = System.currentTimeMillis() - start
                if (elapsed >= totalMs) {
                    playProgress = 0f
                    isPlaying = false
                    break
                }
                playProgress = elapsed.toFloat() / totalMs.toFloat()
                delay(32L)
            }
        }
    }

    // Show error snackbar (soft red, 4s auto-dismiss)
    LaunchedEffect(vm.state.lastError) {
        val err = vm.state.lastError ?: return@LaunchedEffect
        snackbarHostState.showSnackbar(
            message = err,
            duration = SnackbarDuration.Short, // ~4s
        )
        vm.clearError()
    }

    // Show info snackbar
    LaunchedEffect(vm.state.lastInfo) {
        val info = vm.state.lastInfo ?: return@LaunchedEffect
        snackbarHostState.showSnackbar(
            message = info,
            duration = SnackbarDuration.Short,
        )
        vm.clearInfo()
    }

    fun playMidi(path: String?) {
        path ?: return
        val ok = MidiPlayer.play(path, MidiPlayer.sf2Path(context)) { pcm ->
            vm.updatePcm(pcm)
        }
        if (ok) {
            playProgress = 0f
            isPlaying = true
        }
    }

    Scaffold(
        containerColor = StudioColors.Background,
        snackbarHost = {
            SnackbarHost(hostState = snackbarHostState) { data ->
                val isError = data.visuals.message.startsWith("Lỗi") ||
                    data.visuals.message.contains("Exception", ignoreCase = true)
                Snackbar(
                    snackbarData = data,
                    containerColor = if (isError) StudioColors.Error else StudioColors.SurfaceElevated,
                    contentColor = if (isError) StudioColors.Background else StudioColors.TextPrimary,
                    shape = RoundedCornerShape(12.dp),
                )
            }
        },
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .background(StudioColors.Background)
                .padding(innerPadding)
                .padding(horizontal = 12.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            // Tier 1: Slim TopBar + Compact FilterChips
            StudioTopBar(
                ptlActive = vm.state.usePtlModel,
                privacyMode = vm.state.tools.privacyMode,
                onTogglePtl = { vm.togglePtlModel(context) },
                onOpenMix = {
                    scope.launch { vm.loadMixInfo() }
                    showMixSheet = true
                },
                onOpenDna = {
                    scope.launch { vm.loadDnaInfo() }
                    showDnaSheet = true
                },
                onOpenStudioTools = { showToolsSheet = true },
            )

            ParamChipsGrid(
                mood = mood,
                moods = moods,
                onMoodChange = { mood = it },
                key = key,
                keys = keys,
                onKeyChange = { key = it },
                bpm = bpm,
                bpms = bpms,
                onBpmChange = { bpm = it },
                instrument = instrument,
                instruments = instruments,
                onInstrumentChange = { instrument = it },
                groove = groove,
                grooves = grooves,
                onGrooveChange = { groove = it },
            )

            // Tier 2: Main Native Canvas Piano Roll (~40% height) + Glowing Waveform (48dp)
            PianoRollCanvas(
                notes = vm.state.pianoNotes,
                totalBeats = vm.state.totalBeats,
                bpm = bpm,
                isGenerating = vm.state.isGenerating,
                isPlaying = isPlaying,
                playProgress = playProgress,
                modifier = Modifier.weight(1f),
            )

            WaveformCard(
                pcm = vm.state.lastPcm,
                playProgress = playProgress,
                isPlaying = isPlaying,
            )

            // Tier 3: Critic Bar + 2x2 Action Buttons
            CriticBar(
                score = vm.state.lastScore,
                notes = vm.state.lastNotes,
                durationSec = vm.state.lastDuration,
                instrument = instrument,
                keyName = key,
            )

            ActionButtonsGrid(
                isGenerating = vm.state.isGenerating,
                hasTrack = vm.state.lastMidiPath != null,
                onGenerate = {
                    scope.launch {
                        val st = vm.generateQuick(
                            context = context,
                            mood = mood,
                            key = key,
                            bpm = bpm,
                            instrument = instrument,
                            groove = groove,
                            durationSec = 8,
                            filesDir = context.filesDir,
                        )
                        playMidi(st.lastMidiPath)
                    }
                },
                onVary = {
                    scope.launch {
                        val st = vm.varyTrack(
                            context = context,
                            mood = mood,
                            key = key,
                            bpm = bpm,
                            instrument = instrument,
                            groove = groove,
                            durationSec = 8,
                            filesDir = context.filesDir,
                        )
                        playMidi(st.lastMidiPath)
                    }
                },
                onExtend = {
                    scope.launch {
                        val st = vm.extendTrack(
                            context = context,
                            mood = mood,
                            key = key,
                            bpm = bpm,
                            instrument = instrument,
                            groove = groove,
                            addSec = 8,
                            filesDir = context.filesDir,
                        )
                        playMidi(st.lastMidiPath)
                    }
                },
                onSave = {
                    val saved = saveToDownloads(context, vm.state.lastMidiPath)
                    vm.showInfo(if (saved) "Đã lưu MIDI vào Downloads" else "Không lưu được file MIDI")
                },
            )
        }
    }

    if (showMixSheet) {
        MixSheet(
            tracks = vm.state.mixTracks,
            onVolumeChange = { name, v -> vm.updateTrackVolume(name, v) },
            onPanChange = { name, p -> vm.updateTrackPan(name, p) },
            onDismiss = { showMixSheet = false },
        )
    }

    if (showDnaSheet) {
        DnaSheet(
            dna = vm.state.dnaInfo,
            onVaryWithDna = { variant ->
                scope.launch {
                    val st = vm.varyTrack(
                        context = context,
                        mood = mood,
                        key = key,
                        bpm = bpm,
                        instrument = instrument,
                        groove = groove,
                        durationSec = 8,
                        filesDir = context.filesDir,
                        variant = variant,
                    )
                    playMidi(st.lastMidiPath)
                }
            },
            onDismiss = { showDnaSheet = false },
        )
    }

    if (showToolsSheet) {
        StudioFeaturesSheet(
            tools = vm.state.tools,
            hasTrack = vm.state.lastMidiPath != null,
            hasPrevTrack = vm.state.prevMidiPath != null,
            onUpdateTools = { vm.updateTools(it) },
            onShareMidi = {
                val ok = ShareHelper.shareMidi(context, vm.state.lastMidiPath)
                vm.showInfo(if (ok) "Đang mở chia sẻ MIDI" else "Chưa có file MIDI để chia sẻ")
            },
            onCompareAB = { scope.launch { vm.compareAB() } },
            onDiffMidi = { scope.launch { vm.diffMidi() } },
            onExportDashboardPng = { scope.launch { vm.exportDashboardPng(context.filesDir) } },
            onScheduleBackgroundJob = {
                GenerationWorker.enqueueWhenCharging(context, mood, key, bpm, instrument, groove)
                vm.showInfo("Đã xếp lịch sinh nhạc nền khi sạc pin")
            },
            onExplainCurrent = { scope.launch { vm.explainCurrentTrack(mood, key, bpm, groove) } },
            onDismiss = { showToolsSheet = false },
        )
    }
}
