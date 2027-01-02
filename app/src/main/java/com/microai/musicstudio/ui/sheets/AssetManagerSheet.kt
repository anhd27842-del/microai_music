package com.microai.musicstudio.ui.sheets

import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.IconButton
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.microai.musicstudio.assets.AssetDownloadManager
import com.microai.musicstudio.assets.AssetRegistry
import com.microai.musicstudio.assets.DownloadState
import com.microai.musicstudio.assets.DownloadStatus
import com.microai.musicstudio.os.StorageAccess
import com.microai.musicstudio.ui.StudioColors
import com.microai.musicstudio.ui.components.OpenExternalIcon
import com.microai.musicstudio.ui.components.TrashIcon
import kotlinx.coroutines.delay
import java.io.File
import java.util.Locale

/**
 * Bottom Sheet "Trạm tài nguyên 📦": quản lý model ONNX và SoundFont trong thư mục
 * /storage/emulated/0/music_model/ (ngoài cùng cấp Android/, không bị xóa khi gỡ app).
 *
 * Chức năng:
 *  - Danh sách preset model/SF2 với trạng thái: Chưa có / Đang tải kèm % / Đã có / Lỗi.
 *  - Thanh tiến độ + số byte đã tải + nút Huỷ tải.
 *  - Thông báo lỗi rõ ràng (banner + inline) khi tải thất bại / file sai kích thước / mất mạng...
 *  - Ô nhập link tùy chỉnh + tên file + nút "Tải".
 *  - Danh sách file đã có trên máy + nút 🗑 Xoá.
 *  - Nút "Mở thư mục music_model" để user tự copy/paste file.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AssetManagerSheet(
    context: Context,
    onModelSelected: (String) -> Unit,
    onSf2Selected: (String) -> Unit,
    onDismiss: () -> Unit,
) {
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    val downloadManager = AssetDownloadManager.get(context)
    val prefs = remember(context) {
        context.applicationContext.getSharedPreferences("microai_prefs", Context.MODE_PRIVATE)
    }

    var customUrl by remember { mutableStateOf("") }
    var customName by remember { mutableStateOf("") }
    var isCustomTypeModel by remember { mutableStateOf(true) }
    var customTargetPath by remember {
        mutableStateOf(prefs.getString("last_custom_asset_target", null))
    }
    var actionError by remember { mutableStateOf<String?>(null) }
    var refreshTick by remember { mutableIntStateOf(0) }
    var permissionGranted by remember { mutableStateOf(StorageAccess.hasStoragePermission(context)) }

    val modelsDir = AssetRegistry.modelsDir(context)
    val soundfontsDir = AssetRegistry.soundfontsDir(context)

    // Đọc snapshot state của manager để Compose tự recompose khi tiến độ / lỗi thay đổi.
    val modelRows = AssetRegistry.PRESET_MODELS.map { preset ->
        val file = File(modelsDir, preset.name)
        Triple(preset, file, downloadManager.stateFor(file))
    }
    val sf2Rows = AssetRegistry.PRESET_SOUNDFONTS.map { preset ->
        val file = File(soundfontsDir, preset.name)
        Triple(preset, file, downloadManager.stateFor(file))
    }
    val customTarget = customTargetPath?.let { File(it) }
    val customState = customTarget?.let { downloadManager.stateFor(it) }

    // Tải thành công / thất bại / huỷ -> làm mới danh sách file đã có.
    val downloadSignature = (
        modelRows.map { it.third?.status } +
            sf2Rows.map { it.third?.status } +
            listOf(customState?.status)
        ).joinToString("|") { it?.name ?: "-" }

    LaunchedEffect(Unit) {
        while (!permissionGranted) {
            delay(500)
            if (StorageAccess.hasStoragePermission(context)) {
                permissionGranted = true
            }
        }
    }

    LaunchedEffect(downloadSignature, permissionGranted) {
        refreshTick++
    }

    val installedModels = remember(refreshTick, permissionGranted) {
        AssetRegistry.listInstalledModels(context)
    }
    val installedSf2 = remember(refreshTick, permissionGranted) {
        AssetRegistry.listInstalledSoundfonts(context)
    }

    val failedRows = (modelRows + sf2Rows).filter { row ->
        row.third?.status == DownloadStatus.FAILED && !row.third?.error.isNullOrBlank()
    }
    val failureCandidates = mutableListOf<Pair<String, Long>>()
    if (!actionError.isNullOrBlank()) {
        failureCandidates.add(actionError!! to Long.MAX_VALUE)
    }
    failedRows.forEach { row ->
        val state = row.third
        failureCandidates.add(
            "Tải ${row.second.name} thất bại: ${state?.error ?: "Lỗi không rõ"}" to
                (state?.updatedAtMs ?: 0L)
        )
    }
    if (customState?.status == DownloadStatus.FAILED && !customState.error.isNullOrBlank()) {
        failureCandidates.add(
            "Tải ${customTarget?.name ?: "file"} thất bại: ${customState.error}" to customState.updatedAtMs
        )
    }
    val bannerError = failureCandidates.maxByOrNull { it.second }?.first

    val dismissErrors: () -> Unit = {
        actionError = null
        (modelRows + sf2Rows).forEach { row ->
            if (row.third?.status == DownloadStatus.FAILED) {
                downloadManager.clearState(row.second)
            }
        }
        customTarget?.let { file ->
            if (downloadManager.stateFor(file)?.status == DownloadStatus.FAILED) {
                downloadManager.clearState(file)
            }
        }
    }

    val deleteInstalled: (File) -> Unit = { file ->
        val deleted = AssetRegistry.deleteFile(file)
        if (!deleted && file.exists()) {
            actionError = "Không xoá được ${file.name}. Hãy kiểm tra quyền truy cập bộ nhớ."
        } else {
            downloadManager.clearState(file)
            refreshTick++
        }
    }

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
                text = "TRẠM TÀI NGUYÊN 📦",
                color = StudioColors.Primary,
                fontSize = 16.sp,
                fontWeight = FontWeight.Bold,
                letterSpacing = 1.sp,
            )
            Text(
                text = "Model và SoundFont lưu tại /storage/emulated/0/music_model/ (không dùng Android/data).\nGỡ app sẽ KHÔNG mất file đã tải.",
                color = StudioColors.TextSecondary,
                fontSize = 11.sp,
            )

            if (!permissionGranted) {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(12.dp))
                        .background(StudioColors.Error.copy(alpha = 0.12f))
                        .border(1.dp, StudioColors.Error.copy(alpha = 0.5f), RoundedCornerShape(12.dp))
                        .padding(12.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    Text(
                        text = "CHƯA CÓ QUYỀN TRUY CẬP BỘ NHỚ",
                        color = StudioColors.Error,
                        fontSize = 11.sp,
                        fontWeight = FontWeight.Bold,
                        letterSpacing = 0.5.sp,
                    )
                    Text(
                        text = "Cần quyền ghi bộ nhớ công khai để lưu model/SF2 tại /storage/emulated/0/music_model/. Trên Android 11+ hãy bật \"Cho phép quản lý tất cả tệp\".",
                        color = StudioColors.TextSecondary,
                        fontSize = 10.sp,
                    )
                    Button(onClick = { StorageAccess.requestStoragePermission(context) }) {
                        Text(
                            text = "Cấp quyền bộ nhớ",
                            color = StudioColors.Background,
                            fontWeight = FontWeight.Bold,
                        )
                    }
                }
            }

            if (!bannerError.isNullOrBlank()) {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(12.dp))
                        .background(StudioColors.Error.copy(alpha = 0.14f))
                        .border(1.dp, StudioColors.Error.copy(alpha = 0.6f), RoundedCornerShape(12.dp))
                        .padding(12.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    Text(
                        text = "CÓ LỖI KHI TẢI TÀI NGUYÊN",
                        color = StudioColors.Error,
                        fontSize = 11.sp,
                        fontWeight = FontWeight.Bold,
                        letterSpacing = 0.5.sp,
                    )
                    Text(
                        text = bannerError,
                        color = StudioColors.TextPrimary,
                        fontSize = 11.sp,
                    )
                    Button(onClick = { dismissErrors() }) {
                        Text(
                            text = "Đã hiểu",
                            color = StudioColors.Background,
                            fontWeight = FontWeight.Bold,
                        )
                    }
                }
            }

            // ---- MODEL ----
            SectionTitle("MÔ HÌNH AI (ONNX)")
            modelRows.forEach { row ->
                val preset = row.first
                val file = row.second
                val state = row.third
                val length = if (file.isFile) file.length() else 0L
                val installed = file.isFile && length > 1024L && length == preset.sizeBytes
                val corrupt = !installed && file.isFile && length > 1024L
                PresetRow(
                    title = preset.displayName,
                    subtitle = "${preset.name} · ${formatSize(preset.sizeBytes)}",
                    installed = installed,
                    corrupt = corrupt,
                    state = state,
                    installEnabled = preset.defaultUrl.isNotBlank() && permissionGranted,
                    onInstall = {
                        actionError = null
                        if (!permissionGranted) {
                            actionError = "Hãy cấp quyền truy cập bộ nhớ trước khi tải."
                        } else if (preset.defaultUrl.isBlank()) {
                            actionError = "Chưa có link tải cho ${preset.name}"
                        } else {
                            downloadManager.download(
                                url = preset.defaultUrl,
                                destFile = file,
                                expectedSize = preset.sizeBytes,
                            )
                        }
                    },
                    onCancel = { downloadManager.cancel(file) },
                    onSelect = {
                        if (installed) {
                            onModelSelected(file.absolutePath)
                        } else {
                            actionError = "File ${preset.name} không hợp lệ hoặc chưa đủ kích thước. Hãy tải lại."
                        }
                    },
                    onDelete = {
                        actionError = null
                        val deleted = AssetRegistry.deleteFile(file)
                        if (!deleted && file.exists()) {
                            actionError = "Không xoá được ${preset.name}. Hãy kiểm tra quyền bộ nhớ."
                        } else {
                            downloadManager.clearState(file)
                            refreshTick++
                        }
                    },
                )
            }

            // ---- SOUNDFONT ----
            SectionTitle("ÂM THANH (SF2 / SF3)")
            sf2Rows.forEach { row ->
                val preset = row.first
                val file = row.second
                val state = row.third
                val length = if (file.isFile) file.length() else 0L
                val installed = file.isFile && length > 1024L && length == preset.sizeBytes
                val corrupt = !installed && file.isFile && length > 1024L
                PresetRow(
                    title = preset.displayName,
                    subtitle = "${preset.name} · ${formatSize(preset.sizeBytes)}",
                    installed = installed,
                    corrupt = corrupt,
                    state = state,
                    installEnabled = preset.defaultUrl.isNotBlank() && permissionGranted,
                    onInstall = {
                        actionError = null
                        if (!permissionGranted) {
                            actionError = "Hãy cấp quyền truy cập bộ nhớ trước khi tải."
                        } else if (preset.defaultUrl.isBlank()) {
                            actionError = "Chưa có link tải cho ${preset.name}"
                        } else {
                            downloadManager.download(
                                url = preset.defaultUrl,
                                destFile = file,
                                expectedSize = preset.sizeBytes,
                            )
                        }
                    },
                    onCancel = { downloadManager.cancel(file) },
                    onSelect = {
                        if (installed) {
                            onSf2Selected(file.absolutePath)
                        } else {
                            actionError = "File ${preset.name} không hợp lệ hoặc chưa đủ kích thước. Hãy tải lại."
                        }
                    },
                    onDelete = {
                        actionError = null
                        val deleted = AssetRegistry.deleteFile(file)
                        if (!deleted && file.exists()) {
                            actionError = "Không xoá được ${preset.name}. Hãy kiểm tra quyền bộ nhớ."
                        } else {
                            downloadManager.clearState(file)
                            refreshTick++
                        }
                    },
                )
            }

            // ---- Link tùy chỉnh ----
            SectionTitle("TẢI TỪ LIÊN KẾT TÙY CHỈNH")
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                OutlinedTextField(
                    value = customUrl,
                    onValueChange = {
                        customUrl = it
                        actionError = null
                    },
                    label = { Text(text = "URL file (HuggingFace resolve/main / GitHub raw)", color = StudioColors.TextSecondary) },
                    modifier = Modifier.weight(1f),
                    singleLine = true,
                )
                Spacer(Modifier.width(8.dp))
                OutlinedTextField(
                    value = customName,
                    onValueChange = {
                        customName = it
                        actionError = null
                    },
                    label = { Text(text = "Tên file", color = StudioColors.TextSecondary) },
                    modifier = Modifier.width(120.dp),
                    singleLine = true,
                )
            }
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Switch(
                    checked = isCustomTypeModel,
                    onCheckedChange = { isCustomTypeModel = it },
                    colors = SwitchDefaults.colors(
                        checkedThumbColor = StudioColors.TextPrimary,
                        checkedTrackColor = StudioColors.Primary,
                        uncheckedThumbColor = StudioColors.TextSecondary,
                        uncheckedTrackColor = StudioColors.Border,
                    ),
                )
                Text(
                    text = if (isCustomTypeModel) "Model ONNX" else "SoundFont",
                    color = StudioColors.TextSecondary,
                    fontSize = 12.sp,
                    modifier = Modifier.weight(1f),
                )
                Button(
                    onClick = {
                        actionError = null
                        if (!permissionGranted) {
                            actionError = "Hãy cấp quyền truy cập bộ nhớ trước khi tải."
                            return@Button
                        }
                        val url = customUrl.trim()
                        val rawName = customName.trim()
                        when {
                            url.isBlank() || !(url.startsWith("http://") || url.startsWith("https://")) -> {
                                actionError = "URL không hợp lệ (phải bắt đầu bằng http:// hoặc https://)"
                            }
                            rawName.isBlank() || rawName == "." || rawName == ".." ||
                                rawName.contains('/') || rawName.contains('\\') ||
                                rawName.startsWith(".") -> {
                                actionError = "Tên file không hợp lệ (không được chứa /, \\ hoặc bắt đầu bằng dấu chấm)"
                            }
                            else -> {
                                val destName = when {
                                    rawName.contains('.') -> rawName
                                    isCustomTypeModel -> "$rawName.onnx"
                                    else -> "$rawName.sf2"
                                }
                                val targetDir = if (isCustomTypeModel) modelsDir else soundfontsDir
                                val dest = File(targetDir, destName)
                                customTargetPath = dest.absolutePath
                                prefs.edit().putString("last_custom_asset_target", dest.absolutePath).apply()
                                downloadManager.download(
                                    url = url,
                                    destFile = dest,
                                    expectedSize = -1L,
                                    overwriteExisting = true,
                                )
                            }
                        }
                    },
                ) {
                    Text(text = "Tải", color = StudioColors.Background, fontWeight = FontWeight.Bold)
                }
            }

            // Tiến độ / trạng thái / lỗi của file tùy chỉnh
            if (customTarget != null && customState != null) {
                when {
                    customState.isActive -> {
                        val percent = customState.percent
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(10.dp))
                                .background(StudioColors.SurfaceElevated)
                                .border(1.dp, StudioColors.Border, RoundedCornerShape(10.dp))
                                .padding(10.dp),
                            verticalArrangement = Arrangement.spacedBy(6.dp),
                        ) {
                            Text(
                                text = if (customState.status == DownloadStatus.VERIFYING) {
                                    "Đang kiểm tra ${customTarget.name}..."
                                } else if (percent != null) {
                                    "Đang tải ${customTarget.name}... $percent%"
                                } else {
                                    "Đang tải ${customTarget.name}..."
                                },
                                color = StudioColors.Primary,
                                fontSize = 11.sp,
                                fontWeight = FontWeight.SemiBold,
                            )
                            val progress = customState.progress
                            if (customState.status == DownloadStatus.VERIFYING) {
                                ProgressBar(1f)
                            } else if (progress != null) {
                                ProgressBar(progress)
                                Text(
                                    text = "${formatSize(customState.downloadedBytes)} / ${formatSize(customState.totalBytes)}",
                                    color = StudioColors.TextSecondary,
                                    fontSize = 10.sp,
                                )
                            } else {
                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                                ) {
                                    CircularProgressIndicator(
                                        color = StudioColors.Primary,
                                        strokeWidth = 2.dp,
                                        modifier = Modifier.size(14.dp),
                                    )
                                    Text(
                                        text = "Đã tải ${formatSize(customState.downloadedBytes)}",
                                        color = StudioColors.TextSecondary,
                                        fontSize = 10.sp,
                                    )
                                }
                            }
                            Button(onClick = { downloadManager.cancel(customTarget) }) {
                                Text(text = "Huỷ tải", color = StudioColors.Background, fontWeight = FontWeight.Bold)
                            }
                        }
                    }
                    customState.status == DownloadStatus.SUCCESS -> {
                        Text(
                            text = "Đã tải: ${customTarget.name} (${formatSize(customTarget.length())})",
                            color = StudioColors.Success,
                            fontSize = 11.sp,
                        )
                    }
                    customState.status == DownloadStatus.CANCELLED -> {
                        Text(
                            text = "Đã huỷ tải ${customTarget.name}",
                            color = StudioColors.Warning,
                            fontSize = 11.sp,
                        )
                    }
                    customState.status == DownloadStatus.FAILED -> {
                        Text(
                            text = "Lỗi: ${customState.error ?: "Không rõ nguyên nhân"}",
                            color = StudioColors.Error,
                            fontSize = 11.sp,
                        )
                    }
                    else -> Unit
                }
            }

            // ---- File đã có ----
            SectionTitle("FILE ĐÃ CÓ TRÊN MÁY")
            if (installedModels.isEmpty() && installedSf2.isEmpty()) {
                Text(text = "Chưa có file nào.", color = StudioColors.TextMuted, fontSize = 11.sp)
            } else {
                installedModels.forEach { file ->
                    InstalledFileRow(
                        name = file.name,
                        size = formatSize(file.length()),
                        type = "Model",
                        onOpen = { onModelSelected(file.absolutePath) },
                        onDelete = { deleteInstalled(file) },
                    )
                }
                installedSf2.forEach { file ->
                    InstalledFileRow(
                        name = file.name,
                        size = formatSize(file.length()),
                        type = "SF2/SF3",
                        onOpen = { onSf2Selected(file.absolutePath) },
                        onDelete = { deleteInstalled(file) },
                    )
                }
            }

            // ---- Mở thư mục ----
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.Center,
            ) {
                Button(onClick = { openFolder(context) }) {
                    Text(
                        text = "Mở thư mục music_model",
                        color = StudioColors.Background,
                        fontWeight = FontWeight.Bold,
                    )
                }
            }
        }
    }
}

@Composable
private fun SectionTitle(text: String) {
    Column(
        modifier = Modifier.fillMaxWidth().padding(vertical = 6.dp),
        verticalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        Text(
            text = text,
            color = StudioColors.TextMuted,
            fontSize = 10.sp,
            fontWeight = FontWeight.Bold,
            letterSpacing = 1.sp,
        )
        Box(
            modifier = Modifier.fillMaxWidth().height(1.dp).background(StudioColors.Border),
        )
    }
}

@Composable
private fun ProgressBar(fraction: Float) {
    Box(
        modifier = Modifier
            .fillMaxWidth()
            .height(6.dp)
            .clip(RoundedCornerShape(3.dp))
            .background(StudioColors.Border),
    ) {
        Box(
            modifier = Modifier
                .fillMaxWidth(fraction.coerceIn(0f, 1f))
                .height(6.dp)
                .clip(RoundedCornerShape(3.dp))
                .background(StudioColors.Primary),
        )
    }
}

@Composable
private fun PresetRow(
    title: String,
    subtitle: String,
    installed: Boolean,
    corrupt: Boolean,
    state: DownloadState?,
    installEnabled: Boolean,
    onInstall: () -> Unit,
    onCancel: () -> Unit,
    onSelect: () -> Unit,
    onDelete: () -> Unit,
) {
    val running = state?.isActive == true
    val verifying = state?.status == DownloadStatus.VERIFYING
    val failed = !installed && state?.status == DownloadStatus.FAILED
    val cancelled = !installed && state?.status == DownloadStatus.CANCELLED
    val percent = state?.percent
    val statusText = when {
        verifying -> "Đang kiểm tra file..."
        running -> if (percent != null) "Đang tải $percent%" else "Đang tải..."
        installed -> "Đã có"
        failed -> "Lỗi tải"
        corrupt -> "File không hợp lệ"
        cancelled -> "Đã huỷ"
        else -> "Chưa có"
    }
    val statusColor = when {
        verifying || running -> StudioColors.Primary
        installed -> StudioColors.Success
        failed -> StudioColors.Error
        corrupt || cancelled -> StudioColors.Warning
        else -> StudioColors.TextMuted
    }

    Column(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(12.dp))
            .background(StudioColors.SurfaceElevated)
            .border(1.dp, StudioColors.Border, RoundedCornerShape(12.dp))
            .padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Column(modifier = Modifier.weight(1f).padding(end = 8.dp)) {
                Text(
                    text = title,
                    color = StudioColors.TextPrimary,
                    fontSize = 13.sp,
                    fontWeight = FontWeight.SemiBold,
                )
                Text(text = subtitle, color = StudioColors.TextSecondary, fontSize = 10.sp)
            }
            Text(
                text = statusText,
                color = statusColor,
                fontSize = 11.sp,
                fontWeight = FontWeight.Bold,
            )
        }

        if (running) {
            val progress = state?.progress
            if (verifying) {
                ProgressBar(1f)
                Text(
                    text = "Đang kiểm tra toàn vẹn file đã tải...",
                    color = StudioColors.TextSecondary,
                    fontSize = 10.sp,
                )
            } else if (progress != null) {
                ProgressBar(progress)
                Text(
                    text = "${formatSize(state?.downloadedBytes ?: 0L)} / ${formatSize(state?.totalBytes ?: -1L)} · ${percent ?: 0}%",
                    color = StudioColors.TextSecondary,
                    fontSize = 10.sp,
                )
            } else {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    CircularProgressIndicator(
                        color = StudioColors.Primary,
                        strokeWidth = 2.dp,
                        modifier = Modifier.size(14.dp),
                    )
                    Text(
                        text = "Đã tải ${formatSize(state?.downloadedBytes ?: 0L)}",
                        color = StudioColors.TextSecondary,
                        fontSize = 10.sp,
                    )
                }
            }
        }

        if (failed && !state?.error.isNullOrBlank()) {
            Text(
                text = "Lỗi: ${state?.error}",
                color = StudioColors.Error,
                fontSize = 10.sp,
            )
        }

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            if (running) {
                Button(onClick = onCancel) {
                    Text(
                        text = "Huỷ tải",
                        color = StudioColors.Background,
                        fontWeight = FontWeight.Bold,
                    )
                }
            } else {
                Button(
                    onClick = { if (installed) onSelect() else onInstall() },
                    enabled = installed || installEnabled,
                ) {
                    Text(
                        text = when {
                            installed -> "Chọn"
                            failed || corrupt || cancelled -> "Tải lại"
                            else -> "Tải"
                        },
                        color = StudioColors.Background,
                        fontWeight = FontWeight.Bold,
                    )
                }
                if (installed) {
                    IconButton(onClick = onDelete) {
                        TrashIcon(color = StudioColors.Error, size = 18.dp)
                    }
                }
            }
        }
    }
}

@Composable
private fun InstalledFileRow(
    name: String,
    size: String,
    type: String,
    onOpen: () -> Unit,
    onDelete: () -> Unit,
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(10.dp))
            .background(StudioColors.SurfaceElevated)
            .border(1.dp, StudioColors.Border.copy(alpha = 0.5f), RoundedCornerShape(10.dp))
            .padding(horizontal = 10.dp, vertical = 8.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(text = name, color = StudioColors.TextPrimary, fontSize = 12.sp, fontWeight = FontWeight.Medium, maxLines = 1)
            Text(text = "$type · $size", color = StudioColors.TextSecondary, fontSize = 9.sp)
        }
        Spacer(Modifier.weight(1f))
        IconButton(onClick = onOpen) {
            OpenExternalIcon(color = StudioColors.Primary, size = 18.dp)
        }
        IconButton(onClick = onDelete) {
            TrashIcon(color = StudioColors.Error, size = 18.dp)
        }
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

/** Mở thư mục music_model/ bằng DocumentsUI (content URI, không dùng Uri.fromFile). */
private fun openFolder(context: Context) {
    if (!StorageAccess.hasStoragePermission(context)) {
        StorageAccess.requestStoragePermission(context)
        return
    }
    val folder = AssetRegistry.rootDir(context)
    try {
        if (!folder.exists()) folder.mkdirs()
    } catch (_: Exception) {
    }
    val docUri = Uri.parse(
        "content://com.android.externalstorage.documents/document/primary%3A${AssetRegistry.ROOT_DIR_NAME}"
    )
    val direct = Intent(Intent.ACTION_VIEW).apply {
        setDataAndType(docUri, "vnd.android.document/directory")
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION)
    }
    try {
        if (context !is android.app.Activity) {
            direct.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }
        context.startActivity(direct)
    } catch (_: Exception) {
        try {
            val picker = Intent(Intent.ACTION_OPEN_DOCUMENT_TREE)
            if (context !is android.app.Activity) picker.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            context.startActivity(picker)
        } catch (_: Exception) {
        }
    }
}
