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
import androidx.compose.runtime.DisposableEffect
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
import com.microai.musicstudio.assets.AssetRegistry
import com.microai.musicstudio.export.AudioExporter
import com.microai.musicstudio.os.DeviceGuard
import com.microai.musicstudio.os.GenerationWorker
import com.microai.musicstudio.os.ShareHelper
import com.microai.musicstudio.os.StorageAccess
import com.microai.musicstudio.saveToDownloads
import com.microai.musicstudio.ui.components.ActionButtonsGrid
import com.microai.musicstudio.ui.components.CriticBar
import com.microai.musicstudio.ui.components.EngineModeSelector
import com.microai.musicstudio.ui.components.ParamChipsGrid
import com.microai.musicstudio.ui.components.PianoRollCanvas
import com.microai.musicstudio.ui.components.StudioTopBar
import com.microai.musicstudio.ui.components.WaveformCard
import com.microai.musicstudio.ui.sheets.AssetManagerSheet
import com.microai.musicstudio.ui.sheets.DnaSheet
import com.microai.musicstudio.ui.sheets.MixSheet
import com.microai.musicstudio.ui.sheets.SettingsSheet
import com.microai.musicstudio.ui.sheets.StudioFeaturesSheet
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File

/**
 * Màn hình chính Dark Studio Pro (1 màn hình, 1 tay, 3 tầng):
 * - Có thanh chọn nguồn sinh nhạc rõ ràng: AI Model (ONNX) hoặc Python thuần.
 * - Đồng bộ playhead & hiệu ứng bụi màu bay lên trực tiếp với luồng phát MidiPlayer thực tế.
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
    var showAssetManagerSheet by remember { mutableStateOf(false) }
    var showSettingsSheet by remember { mutableStateOf(false) }

    var isPlaying by remember { mutableStateOf(false) }
    var playProgress by remember { mutableFloatStateOf(0f) }
    var storageGranted by remember { mutableStateOf(StorageAccess.hasStoragePermission(context)) }
    var assetRevision by remember { mutableIntStateOf(0) }

    val aiModelAvailable = remember(
        vm.state.selectedModelPath,
        showAssetManagerSheet,
        storageGranted,
        assetRevision,
        vm.state.lastInfo,
        vm.state.lastError,
    ) {
        AssetRegistry.isValidModelFile(vm.resolvedModelFile(context))
    }
    val resolvedSf2Path = remember(
        vm.state.selectedSf2Path,
        storageGranted,
        assetRevision,
        vm.state.lastInfo,
        vm.state.lastError,
        showSettingsSheet,
    ) {
        vm.sf2Path(context)
    }

    val moods = listOf("thư giãn", "vui", "buồn", "sôi động", "lãng mạn", "epic", "huyền bí")
    val keys = listOf("C", "Am", "Dm", "Em", "F", "G", "Bm", "A")
    val bpms = listOf("60", "80", "100", "120", "140", "160", "180", "200")
    val instruments = listOf("piano", "epiano", "strings", "synth", "pad", "guitar", "bass", "organ")
    val grooves = listOf(
        "pop_straight", "pop_bounce", "trap", "bossa_nova", "swing_jazz",
        "shuffle_blues", "half_time", "waltz_3_4", "lofi_chill", "rock_drive",
        "edm_four_on_floor", "reggae_skank", "funk_sync", "afrobeat", "latin_son",
    )

    LaunchedEffect(Unit) {
        vm.restoreSettings(context)
        if (storageGranted) {
            withContext(Dispatchers.IO) { AssetRegistry.importBundledAssets(context) }
            assetRevision++
        } else {
            StorageAccess.requestStoragePermission(context)
            vm.showInfo("Cần cấp quyền truy cập bộ nhớ để lưu model/SF2 tại /storage/emulated/0/music_model/")
        }
        // Theo dõi khi người dùng quay lại sau khi cấp quyền trong Cài đặt hệ thống.
        if (!storageGranted) {
            while (true) {
                delay(1000)
                val now = withContext(Dispatchers.IO) { StorageAccess.hasStoragePermission(context) }
                if (now) {
                    storageGranted = true
                    withContext(Dispatchers.IO) { AssetRegistry.importBundledAssets(context) }
                    assetRevision++
                    vm.showInfo("Đã cấp quyền truy cập bộ nhớ")
                    break
                }
            }
        }
    }

    DisposableEffect(Unit) {
        onDispose { MidiPlayer.stop() }
    }

    // Cập nhật thông số pin & nhiệt độ khi mở Cài đặt
    LaunchedEffect(showToolsSheet) {
        if (showToolsSheet) {
            val snap = withContext(Dispatchers.IO) { DeviceGuard.snapshot(context) }
            vm.updateDeviceTelemetry(snap.batteryPct, snap.isCharging, snap.thermalLabel)
        }
    }

    // Snackbar lỗi (màu đỏ dịu, tự ẩn 4s)
    LaunchedEffect(vm.state.lastError) {
        val err = vm.state.lastError ?: return@LaunchedEffect
        snackbarHostState.showSnackbar(
            message = err,
            duration = SnackbarDuration.Short,
        )
        vm.clearError()
    }

    // Snackbar thông báo thường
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
        scope.launch {
            val selectedSf2 = vm.sf2Path(context)
            val sf2 = withContext(Dispatchers.IO) {
                MidiPlayer.sf2Path(context, selectedSf2)
            }
            if (!AssetRegistry.isValidSoundfontFile(File(sf2))) {
                isPlaying = false
                playProgress = 0f
                vm.showError("Chưa có SoundFont. Hãy cấp quyền bộ nhớ và tải TimGM6mb.sf2 trong Trạm tài nguyên 📦.")
                return@launch
            }
            val ok = MidiPlayer.play(
                midiPath = path,
                sf2Path = sf2,
                onPcmReady = { pcm -> vm.updatePcm(pcm) },
                onProgress = { progress -> playProgress = progress },
                onComplete = {
                    isPlaying = false
                    playProgress = 0f
                },
                onError = { msg ->
                    isPlaying = false
                    playProgress = 0f
                    vm.showError(msg)
                },
            )
            if (ok) {
                playProgress = 0f
                isPlaying = true
            } else {
                isPlaying = false
            }
        }
    }

    val exportWav: () -> Unit = {
        scope.launch {
            val midiPath = vm.state.lastMidiPath
            if (midiPath == null) {
                vm.showError("Chưa có MIDI để xuất WAV")
                return@launch
            }
            val selectedSf2 = vm.sf2Path(context)
            val sf2 = withContext(Dispatchers.IO) {
                MidiPlayer.sf2Path(context, selectedSf2)
            }
            val wavPath = AudioExporter.exportMidiToWav(
                context = context,
                midiPath = midiPath,
                sf2Path = sf2,
                outName = null,
            )
            if (wavPath != null) {
                vm.showInfo("Đã xuất WAV: $wavPath")
            } else {
                vm.showError("Không xuất được WAV (thiếu SF2/MIDI hoặc chưa có quyền bộ nhớ)")
            }
        }
    }

    Scaffold(
        containerColor = StudioColors.Background,
        snackbarHost = {
            SnackbarHost(hostState = snackbarHostState) { data ->
                val msg = data.visuals.message
                val isError = msg.startsWith("Lỗi") ||
                    msg.startsWith("Không") ||
                    msg.startsWith("Thiếu") ||
                    msg.contains("Exception", ignoreCase = true)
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
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            // Tầng 1: TopBar + Bộ chọn Engine + 5 Chip thông số
            StudioTopBar(
                aiActive = vm.state.useAiModel,
                privacyMode = vm.state.tools.privacyMode,
                onOpenMix = {
                    scope.launch { vm.loadMixInfo() }
                    showMixSheet = true
                },
                onOpenDna = {
                    scope.launch { vm.loadDnaInfo() }
                    showDnaSheet = true
                },
                onOpenStudioTools = { showToolsSheet = true },
                onOpenAssetManager = { showAssetManagerSheet = true },
                onOpenSettings = { showSettingsSheet = true },
            )

            EngineModeSelector(
                useAiModel = vm.state.useAiModel,
                aiModelAvailable = aiModelAvailable,
                onSelectMode = { useAi -> vm.setEngineMode(context, useAi) },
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

            // Tầng 2: Piano Roll (hiệu ứng bụi màu bay lên) + Waveform phát sáng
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

            // Tầng 3: Thanh điểm Critic + Lưới 4 nút hành động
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
                        val prevPath = vm.state.lastMidiPath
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
                        if (st.lastError == null && st.lastMidiPath != null && st.lastMidiPath != prevPath) {
                            playMidi(st.lastMidiPath)
                        }
                    }
                },
                onGenerateAi = {
                    scope.launch {
                        val prevPath = vm.state.lastMidiPath
                        val st = vm.generateQuickAi(
                            context = context,
                            mood = mood,
                            key = key,
                            bpm = bpm,
                            instrument = instrument,
                            groove = groove,
                            durationSec = 8,
                            filesDir = context.filesDir,
                        )
                        if (st.lastError == null && st.lastMidiPath != null && st.lastMidiPath != prevPath) {
                            playMidi(st.lastMidiPath)
                        }
                    }
                },
                onVary = {
                    scope.launch {
                        val prevPath = vm.state.lastMidiPath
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
                        if (st.lastError == null && st.lastMidiPath != null && st.lastMidiPath != prevPath) {
                            playMidi(st.lastMidiPath)
                        }
                    }
                },
                onExtend = {
                    scope.launch {
                        val prevPath = vm.state.lastMidiPath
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
                        if (st.lastError == null && st.lastMidiPath != null && st.lastMidiPath != prevPath) {
                            playMidi(st.lastMidiPath)
                        }
                    }
                },
                onSave = {
                    scope.launch {
                        val midiPath = vm.state.lastMidiPath
                        val saved = withContext(Dispatchers.IO) { saveToDownloads(context, midiPath) }
                        vm.showInfo(if (saved) "Đã lưu file MIDI vào Downloads/MicroAI Studio" else "Không lưu được file MIDI")
                    }
                },
                onExportWav = exportWav,
            )
        }
    }

    if (showMixSheet) {
        MixSheet(
            tracks = vm.state.mixTracks,
            onVolumeChange = { name, v -> vm.updateTrackVolume(name, v) },
            onPanChange = { name, p -> vm.updateTrackPan(name, p) },
            onDismiss = {
                showMixSheet = false
                scope.launch { vm.applyMixSettings() }
            },
        )
    }

    if (showDnaSheet) {
        DnaSheet(
            dna = vm.state.dnaInfo,
            onVaryWithDna = { variant ->
                scope.launch {
                    val prevPath = vm.state.lastMidiPath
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
                    if (st.lastError == null && st.lastMidiPath != null && st.lastMidiPath != prevPath) {
                        playMidi(st.lastMidiPath)
                    }
                }
            },
            onDismiss = { showDnaSheet = false },
        )
    }

    if (showToolsSheet) {
        StudioFeaturesSheet(
            tools = vm.state.tools,
            useAiModel = vm.state.useAiModel,
            aiModelAvailable = aiModelAvailable,
            hasTrack = vm.state.lastMidiPath != null,
            hasPrevTrack = vm.state.prevMidiPath != null,
            onSelectEngineMode = { useAi -> vm.setEngineMode(context, useAi) },
            onUpdateTools = { vm.updateTools(it) },
            onShareMidi = {
                val ok = ShareHelper.shareMidi(context, vm.state.lastMidiPath)
                vm.showInfo(if (ok) "Đang mở chia sẻ file MIDI" else "Chưa có file MIDI để chia sẻ")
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

    if (showAssetManagerSheet) {
        AssetManagerSheet(
            context = context,
            onModelSelected = { path ->
                vm.selectModel(context, path)
                showAssetManagerSheet = false
            },
            onSf2Selected = { path ->
                vm.selectSf2(context, path)
                showAssetManagerSheet = false
            },
            onDismiss = { showAssetManagerSheet = false },
        )
    }

    if (showSettingsSheet) {
        SettingsSheet(
            context = context,
            useAiModel = vm.state.useAiModel,
            aiModelAvailable = aiModelAvailable,
            onModeChange = { useAi -> vm.setEngineMode(context, useAi) },
            maxNewTokens = vm.state.maxNewTokens,
            onMaxNewTokensChange = { vm.setMaxNewTokens(context, it) },
            sf2FilePath = resolvedSf2Path,
            onOpenAssetManager = {
                showSettingsSheet = false
                showAssetManagerSheet = true
            },
            onExportWav = exportWav,
            onRefreshModel = {
                vm.refreshModel(context)
                val model = vm.resolvedModelFile(context)
                if (!AssetRegistry.isValidModelFile(model)) {
                    showSettingsSheet = false
                    showAssetManagerSheet = true
                }
            },
            onScanCleanup = { vm.scanCleanup(context) },
            onRunCleanup = { options ->
                val result = vm.runCleanup(context, options)
                assetRevision++
                if (options.cleanSoundfonts) {
                    isPlaying = false
                    playProgress = 0f
                }
                result
            },
            onReleaseRam = {
                val result = vm.releaseRam()
                isPlaying = false
                playProgress = 0f
                result
            },
            onDismiss = { showSettingsSheet = false },
        )
    }
}
