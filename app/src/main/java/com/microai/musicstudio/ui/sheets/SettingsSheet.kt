package com.microai.musicstudio.ui.sheets

import android.content.Context
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.microai.musicstudio.RamReleaseResult
import com.microai.musicstudio.assets.AssetRegistry
import com.microai.musicstudio.os.CleanupOptions
import com.microai.musicstudio.os.CleanupResult
import com.microai.musicstudio.os.CleanupScan
import com.microai.musicstudio.ui.StudioColors
import com.microai.musicstudio.ui.components.EngineModeSelector
import kotlinx.coroutines.launch
import java.io.File
import java.util.Locale

/**
 * Bottom Sheet "Cài đặt ⚙️": chọn engine mode, định nghĩa số lượng token, quản lý sf2,
 * xuất file WAV, dọn dẹp dữ liệu rác / model / SF2 và giải phóng RAM.
 *
 * Chức năng:
 *  - Chọn Engine Mode: AI Model (.onnx) hoặc Python thuần.
 *  - Hiển thị trạng thái model (đã cài / chưa cài).
 *  - Số lượng token tối đa (maxNewTokens) để tối ưu cho thiết bị yếu/mạnh.
 *  - Chọn file SoundFont (.sf2/.sf3) từ thư mục music_model/.
 *  - Xuất MIDI sang WAV (Downloads/MicroAI Studio/).
 *  - Kiểm tra / tải lại model ONNX.
 *  - Dọn cache, file tải dở, MIDI/PNG cũ; tuỳ chọn xoá model ONNX / SoundFont (có xác nhận).
 *  - Giải phóng RAM: dừng phát, đóng phiên ONNX, bỏ PCM/piano roll tạm.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SettingsSheet(
    context: Context,
    useAiModel: Boolean,
    aiModelAvailable: Boolean,
    onModeChange: (Boolean) -> Unit,
    maxNewTokens: Int,
    onMaxNewTokensChange: (Int) -> Unit,
    sf2FilePath: String?,
    onOpenAssetManager: () -> Unit,
    onExportWav: () -> Unit,
    onRefreshModel: () -> Unit,
    onScanCleanup: suspend () -> CleanupScan,
    onRunCleanup: suspend (CleanupOptions) -> CleanupResult,
    onReleaseRam: suspend () -> RamReleaseResult,
    onDismiss: () -> Unit,
) {
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    val scope = rememberCoroutineScope()
    var tokensText by remember { mutableStateOf(maxNewTokens.toString()) }
    val sf2File = sf2FilePath?.let { File(it) }
    val sf2Exists = sf2File != null && AssetRegistry.isValidSoundfontFile(sf2File)

    // ---- Trạng thái dọn dẹp dữ liệu ----
    var scan by remember { mutableStateOf<CleanupScan?>(null) }
    var scanning by remember { mutableStateOf(true) }
    var cleanJunk by remember { mutableStateOf(true) }
    var cleanModels by remember { mutableStateOf(false) }
    var cleanSoundfonts by remember { mutableStateOf(false) }
    var cleaning by remember { mutableStateOf(false) }
    var cleanupMessage by remember { mutableStateOf<String?>(null) }
    var cleanupIsError by remember { mutableStateOf(false) }
    var showConfirmAssets by remember { mutableStateOf(false) }

    // ---- Trạng thái giải phóng RAM ----
    var ramBusy by remember { mutableStateOf(false) }
    var ramMessage by remember { mutableStateOf<String?>(null) }
    var ramMessageIsError by remember { mutableStateOf(false) }

    suspend fun loadScan() {
        scanning = true
        try {
            scan = onScanCleanup()
        } catch (e: Exception) {
            cleanupIsError = true
            cleanupMessage = "Không quét được dung lượng: ${e.message ?: e.javaClass.simpleName}"
        } finally {
            scanning = false
        }
    }

    fun executeCleanup(options: CleanupOptions) {
        if (cleaning) return
        cleaning = true
        cleanupMessage = null
        cleanupIsError = false
        scope.launch {
            try {
                val result = onRunCleanup(options)
                try {
                    scan = onScanCleanup()
                } catch (_: Exception) {
                }
                val details = mutableListOf<String>()
                if (options.cleanJunk) {
                    details.add("rác/cache ${formatSize(result.freedJunkBytes)}")
                }
                if (options.cleanModels) {
                    details.add("${result.deletedModels} model")
                }
                if (options.cleanSoundfonts) {
                    details.add("${result.deletedSoundfonts} SoundFont")
                }
                val detailText = if (details.isEmpty()) "" else " (${details.joinToString(", ")})"
                val failedText = if (result.failedDeletes > 0) {
                    " · ${result.failedDeletes} file không xoá được (kiểm tra quyền bộ nhớ)"
                } else {
                    ""
                }
                cleanupMessage = when {
                    !result.errorMessage.isNullOrBlank() && result.totalFreedBytes <= 0L -> result.errorMessage
                    result.totalFreedBytes <= 0L && result.failedDeletes == 0 -> "Không có dữ liệu nào cần dọn."
                    else -> "Đã dọn dẹp: giải phóng ${formatSize(result.totalFreedBytes)}$detailText$failedText"
                }
                cleanupIsError = !result.errorMessage.isNullOrBlank() || result.failedDeletes > 0
                // Xoá model/SF2 là thao tác nhạy cảm: luôn tắt lại sau khi chạy để tránh xoá nhầm lần sau.
                cleanModels = false
                cleanSoundfonts = false
                cleanJunk = true
            } catch (e: Exception) {
                cleanupIsError = true
                cleanupMessage = "Lỗi khi dọn dẹp: ${e.message ?: e.javaClass.simpleName}"
                cleanModels = false
                cleanSoundfonts = false
            } finally {
                cleaning = false
            }
        }
    }

    LaunchedEffect(Unit) {
        loadScan()
    }

    val runtime = Runtime.getRuntime()
    val javaHeapUsed = (runtime.totalMemory() - runtime.freeMemory()).coerceAtLeast(0L)
    val javaHeapMax = runtime.maxMemory().coerceAtLeast(1L)
    val anyCleanupSelected = cleanJunk || cleanModels || cleanSoundfonts

    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = sheetState,
        containerColor = StudioColors.Surface,
        contentColor = StudioColors.TextPrimary,
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp, vertical = 10.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text(
                text = "CÀI ĐẶT ⚙️",
                color = StudioColors.Primary,
                fontSize = 16.sp,
                fontWeight = FontWeight.Bold,
                letterSpacing = 1.sp,
            )
            Text(
                text = "Cấu hình engine, file tài nguyên, xuất audio và dọn dẹp bộ nhớ.",
                color = StudioColors.TextSecondary,
                fontSize = 11.sp,
            )

            // ---- Engine Mode ----
            SectionTitle("NGUỒN SINH NHẠC")
            EngineModeSelector(
                useAiModel = useAiModel,
                aiModelAvailable = aiModelAvailable,
                onSelectMode = { onModeChange(it) },
            )
            Text(
                text = if (useAiModel) {
                    "AI Model (ONNX) sẽ chạy suy luận qua model thần kinh. Chỉ dùng nếu đã có file .onnx trong Trạm tài nguyên."
                } else {
                    "Python thuần sẽ dùng thuật toán phối khí cục bộ. Ổn định trên mọi thiết bị."
                },
                color = StudioColors.TextSecondary,
                fontSize = 11.sp,
            )

            // ---- Max New Tokens ----
            SectionTitle("SỐ LƯỢT SINH TỐI ĐA")
            val parsedTokens = tokensText.toIntOrNull()
            val tokensValid = parsedTokens != null && parsedTokens in 16..2048
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                OutlinedTextField(
                    value = tokensText,
                    onValueChange = { raw ->
                        val digits = raw.filter { it.isDigit() }.take(5)
                        tokensText = digits
                        val parsed = digits.toIntOrNull()
                        if (parsed != null && parsed in 16..2048) {
                            onMaxNewTokensChange(parsed)
                        }
                    },
                    label = { Text(text = "Số lượng token mới (16–2048)", color = StudioColors.TextSecondary) },
                    modifier = Modifier.weight(1f),
                    isError = !tokensValid,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                    singleLine = true,
                )
            }
            Text(
                text = if (!tokensValid) {
                    "Giá trị phải từ 16 đến 2048. Giá trị không hợp lệ sẽ không được lưu (giữ mức ${maxNewTokens})."
                } else {
                    "Khuyên dùng: 128 cho máy yếu, 256 cho máy mạnh. Số token càng nhiều = nhạc càng dài nhưng chậm hơn."
                },
                color = if (tokensValid) StudioColors.TextSecondary else StudioColors.Error,
                fontSize = 10.sp,
            )

            // ---- SoundFont selection ----
            SectionTitle("ÂM THANH (SF2 / SF3)")
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                OutlinedTextField(
                    value = if (sf2File != null) sf2File.name else "Chưa chọn",
                    onValueChange = {},
                    label = { Text(text = "File SoundFont (.sf2/.sf3)", color = StudioColors.TextSecondary) },
                    modifier = Modifier.weight(1f),
                    readOnly = true,
                )
                Spacer(Modifier.width(8.dp))
                Button(onClick = onOpenAssetManager) {
                    Text(text = "Chọn SF2/SF3", color = StudioColors.Background, fontWeight = FontWeight.Bold)
                }
            }
            if (sf2File != null) {
                Text(
                    text = if (sf2Exists) {
                        "Dùng file: ${sf2File.name} (${formatSize(sf2File.length())})"
                    } else {
                        "File ${sf2File.name} không còn tồn tại — hãy chọn lại trong Trạm tài nguyên 📦"
                    },
                    color = if (sf2Exists) StudioColors.TextSecondary else StudioColors.Error,
                    fontSize = 10.sp,
                )
            }

            // ---- Export WAV ----
            SectionTitle("XUẤT WAV")
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Button(
                    onClick = onExportWav,
                    enabled = sf2Exists,
                ) {
                    Text(text = "Xuất MIDI sang WAV", color = StudioColors.Background, fontWeight = FontWeight.Bold)
                }
                Text(
                    text = if (sf2Exists) {
                        "Kết quả: Downloads/MicroAI Studio/"
                    } else {
                        "Chọn SF2 để xuất"
                    },
                    color = StudioColors.TextSecondary,
                    fontSize = 10.sp,
                )
            }

            // ---- Refresh Model ----
            SectionTitle("QUẢN LÝ MODEL ONNX")
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Button(onClick = onRefreshModel, enabled = true) {
                    Text(text = "Kiểm tra / tải lại model ONNX", color = StudioColors.Background, fontWeight = FontWeight.Bold)
                }
                Text(
                    text = if (aiModelAvailable) "Model đã sẵn sàng" else "Chưa có model",
                    color = StudioColors.TextSecondary,
                    fontSize = 10.sp,
                )
            }

            // ---- Dọn dẹp dữ liệu rác / tài nguyên ----
            SectionTitle("DỌN DẸP DỮ LIỆU RÁC & TÀI NGUYÊN")
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(12.dp))
                    .background(StudioColors.SurfaceElevated)
                    .border(1.dp, StudioColors.Border, RoundedCornerShape(12.dp))
                    .padding(12.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                if (scanning && scan == null) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        CircularProgressIndicator(
                            color = StudioColors.Primary,
                            strokeWidth = 2.dp,
                            modifier = Modifier.size(16.dp),
                        )
                        Text(
                            text = "Đang quét dung lượng...",
                            color = StudioColors.TextSecondary,
                            fontSize = 11.sp,
                        )
                    }
                } else {
                    scan?.let { s ->
                        ScanStatRow("Cache ứng dụng", s.cacheBytes)
                        ScanStatRow("File tải dở (.part/.tmp)", s.tempDownloadBytes)
                        ScanStatRow("MIDI / PNG cũ", s.oldGeneratedBytes)
                        ScanStatRow(
                            label = "Tổng rác có thể dọn",
                            bytes = s.junkBytes,
                            color = StudioColors.Primary,
                            bold = true,
                        )
                        ScanStatRow("Model ONNX (${s.modelCount} file)", s.modelBytes, color = StudioColors.TextSecondary)
                        ScanStatRow("SoundFont (${s.soundfontCount} file)", s.soundfontBytes, color = StudioColors.TextSecondary)
                    }
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    OutlinedButton(
                        onClick = { scope.launch { loadScan() } },
                        enabled = !scanning && !cleaning,
                    ) {
                        Text(
                            text = if (scanning) "Đang quét..." else "Quét lại",
                            color = StudioColors.Primary,
                            fontWeight = FontWeight.SemiBold,
                        )
                    }
                    Spacer(Modifier.weight(1f))
                    Text(
                        text = "Chỉ xoá file rác, không đụng nhạc đang dùng.",
                        color = StudioColors.TextMuted,
                        fontSize = 9.sp,
                    )
                }
            }

            CleanupToggleRow(
                title = "Dọn dữ liệu rác (khuyên dùng)",
                subtitle = "Cache app, file .part/.tmp trong music_model, MIDI/PNG cũ. Giữ lại bài hiện tại và bài trước.",
                checked = cleanJunk,
                enabled = !cleaning,
                onCheckedChange = { cleanJunk = it },
            )
            CleanupToggleRow(
                title = "Xoá toàn bộ model ONNX đã tải (tuỳ chọn)",
                subtitle = "Gồm model AI trong music_model/models/. Sẽ tắt chế độ AI nếu không còn model.",
                checked = cleanModels,
                enabled = !cleaning,
                onCheckedChange = { cleanModels = it },
            )
            CleanupToggleRow(
                title = "Xoá toàn bộ SoundFont SF2/SF3 (tuỳ chọn)",
                subtitle = "Gồm TimGM6mb.sf2 và file tự thêm trong music_model/soundfonts/. Không thể phát/xuất WAV cho tới khi tải lại.",
                checked = cleanSoundfonts,
                enabled = !cleaning,
                onCheckedChange = { cleanSoundfonts = it },
            )

            Button(
                onClick = {
                    cleanupMessage = null
                    if (cleanModels || cleanSoundfonts) {
                        showConfirmAssets = true
                    } else {
                        executeCleanup(
                            CleanupOptions(
                                cleanJunk = cleanJunk,
                                cleanModels = false,
                                cleanSoundfonts = false,
                            )
                        )
                    }
                },
                enabled = !cleaning && !scanning && anyCleanupSelected,
                modifier = Modifier.fillMaxWidth(),
            ) {
                if (cleaning) {
                    CircularProgressIndicator(
                        color = StudioColors.Background,
                        strokeWidth = 2.dp,
                        modifier = Modifier.size(16.dp),
                    )
                    Spacer(Modifier.width(8.dp))
                }
                Text(
                    text = if (cleaning) "Đang dọn dẹp..." else "Dọn dẹp ngay",
                    color = StudioColors.Background,
                    fontWeight = FontWeight.Bold,
                )
            }

            cleanupMessage?.let { message ->
                Text(
                    text = message,
                    color = if (cleanupIsError) StudioColors.Error else StudioColors.Success,
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Medium,
                )
            }

            // ---- Giải phóng RAM ----
            SectionTitle("GIẢI PHÓNG RAM")
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(12.dp))
                    .background(StudioColors.SurfaceElevated)
                    .border(1.dp, StudioColors.Border, RoundedCornerShape(12.dp))
                    .padding(12.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Text(
                    text = "RAM Java đang dùng: ${formatSize(javaHeapUsed)} / ${formatSize(javaHeapMax)}",
                    color = StudioColors.TextPrimary,
                    fontSize = 12.sp,
                    fontWeight = FontWeight.SemiBold,
                )
                Text(
                    text = "Dừng phát nhạc, đóng phiên ONNX đang cache, xoá PCM / piano roll tạm và gọi bộ thu gom rác. " +
                        "Lần tạo nhạc tiếp theo sẽ tự nạp lại model (chậm hơn lần đầu).",
                    color = StudioColors.TextSecondary,
                    fontSize = 10.sp,
                )
                Button(
                    onClick = {
                        if (ramBusy) return@Button
                        ramBusy = true
                        ramMessage = null
                        ramMessageIsError = false
                        scope.launch {
                            try {
                                val result = onReleaseRam()
                                val freedText = if (result.freedBytes > 0L) {
                                    "khoảng ${formatSize(result.freedBytes)}"
                                } else {
                                    "bộ nhớ tạm"
                                }
                                ramMessage = "Đã giải phóng $freedText · RAM Java còn " +
                                    "${formatSize(result.heapUsedBytes)} / ${formatSize(result.heapMaxBytes)}"
                            } catch (e: Exception) {
                                ramMessageIsError = true
                                ramMessage = "Lỗi giải phóng RAM: ${e.message ?: e.javaClass.simpleName}"
                            } finally {
                                ramBusy = false
                            }
                        }
                    },
                    enabled = !ramBusy,
                ) {
                    if (ramBusy) {
                        CircularProgressIndicator(
                            color = StudioColors.Background,
                            strokeWidth = 2.dp,
                            modifier = Modifier.size(16.dp),
                        )
                        Spacer(Modifier.width(8.dp))
                    }
                    Text(
                        text = if (ramBusy) "Đang giải phóng..." else "Giải phóng RAM",
                        color = StudioColors.Background,
                        fontWeight = FontWeight.Bold,
                    )
                }
                ramMessage?.let { message ->
                    Text(
                        text = message,
                        color = if (ramMessageIsError) StudioColors.Error else StudioColors.Success,
                        fontSize = 11.sp,
                        fontWeight = FontWeight.Medium,
                    )
                }
            }

            // ---- Footer ----
            Text(
                text = "MicroAI Music Studio · Dark Studio Pro",
                color = StudioColors.TextSecondary.copy(alpha = 0.6f),
                fontSize = 10.sp,
            )
        }
    }

    if (showConfirmAssets) {
        val pendingOptions = CleanupOptions(
            cleanJunk = cleanJunk,
            cleanModels = cleanModels,
            cleanSoundfonts = cleanSoundfonts,
        )
        val pendingParts = buildList {
            if (pendingOptions.cleanJunk) add("dữ liệu rác/cache")
            if (pendingOptions.cleanModels) add("toàn bộ model ONNX")
            if (pendingOptions.cleanSoundfonts) add("toàn bộ SoundFont SF2/SF3")
        }
        AlertDialog(
            onDismissRequest = { if (!cleaning) showConfirmAssets = false },
            containerColor = StudioColors.SurfaceElevated,
            titleContentColor = StudioColors.TextPrimary,
            textContentColor = StudioColors.TextSecondary,
            title = {
                Text(
                    text = "Xác nhận dọn dẹp?",
                    fontWeight = FontWeight.Bold,
                )
            },
            text = {
                Text(
                    text = "Bạn sắp xoá ${pendingParts.joinToString(", ")}. " +
                        "Model/SoundFont đã xoá sẽ phải tải lại từ đầu và không thể khôi phục. " +
                        "Bài MIDI hiện tại, bài trước và cài đặt vẫn được giữ nguyên.",
                    fontSize = 12.sp,
                )
            },
            confirmButton = {
                Button(
                    onClick = {
                        showConfirmAssets = false
                        executeCleanup(pendingOptions)
                    },
                    enabled = !cleaning,
                ) {
                    Text(
                        text = "Xoá và dọn dẹp",
                        color = StudioColors.Background,
                        fontWeight = FontWeight.Bold,
                    )
                }
            },
            dismissButton = {
                TextButton(
                    onClick = { showConfirmAssets = false },
                    enabled = !cleaning,
                ) {
                    Text(
                        text = "Huỷ",
                        color = StudioColors.TextSecondary,
                        fontWeight = FontWeight.SemiBold,
                    )
                }
            },
        )
    }
}

@Composable
private fun SectionTitle(text: String) {
    Text(
        text = text,
        color = StudioColors.Primary,
        fontSize = 12.sp,
        fontWeight = FontWeight.Bold,
        letterSpacing = 0.5.sp,
    )
}

@Composable
private fun ScanStatRow(
    label: String,
    bytes: Long,
    color: androidx.compose.ui.graphics.Color = StudioColors.TextPrimary,
    bold: Boolean = false,
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(
            text = label,
            color = if (bold) color else StudioColors.TextSecondary,
            fontSize = 11.sp,
            fontWeight = if (bold) FontWeight.SemiBold else FontWeight.Normal,
        )
        Text(
            text = formatSize(bytes),
            color = color,
            fontSize = 11.sp,
            fontWeight = if (bold) FontWeight.Bold else FontWeight.Medium,
        )
    }
}

@Composable
private fun CleanupToggleRow(
    title: String,
    subtitle: String,
    checked: Boolean,
    enabled: Boolean,
    onCheckedChange: (Boolean) -> Unit,
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(10.dp))
            .background(StudioColors.SurfaceElevated)
            .border(1.dp, StudioColors.Border.copy(alpha = 0.7f), RoundedCornerShape(10.dp))
            .padding(horizontal = 10.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(
                text = title,
                color = StudioColors.TextPrimary,
                fontSize = 12.sp,
                fontWeight = FontWeight.SemiBold,
            )
            Text(
                text = subtitle,
                color = StudioColors.TextSecondary,
                fontSize = 10.sp,
            )
        }
        Switch(
            checked = checked,
            onCheckedChange = onCheckedChange,
            enabled = enabled,
            colors = SwitchDefaults.colors(
                checkedThumbColor = StudioColors.TextPrimary,
                checkedTrackColor = StudioColors.Primary,
                uncheckedThumbColor = StudioColors.TextSecondary,
                uncheckedTrackColor = StudioColors.Border,
            ),
        )
    }
}

private fun formatSize(bytes: Long): String {
    if (bytes < 0L) return "—"
    if (bytes < 1024L) return "$bytes B"
    val units = listOf("KB", "MB", "GB", "TB")
    var size = bytes.toDouble()
    var unitIdx = -1
    while (size >= 1024.0 && unitIdx < units.lastIndex) {
        size /= 1024.0
        unitIdx++
    }
    return String.format(Locale.US, "%.1f %s", size, units[unitIdx])
}
