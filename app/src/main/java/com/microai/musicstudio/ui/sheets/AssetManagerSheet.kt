package com.microai.musicstudio.ui.sheets

import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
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
import com.microai.musicstudio.os.StorageAccess
import com.microai.musicstudio.ui.StudioColors
import com.microai.musicstudio.ui.components.OpenExternalIcon
import com.microai.musicstudio.ui.components.TrashIcon
import kotlinx.coroutines.delay
import java.io.File

/**
 * Bottom Sheet "Trạm tài nguyên 📦": quản lý model ONNX và SoundFont trong thư mục
 * /storage/emulated/0/music_model/ (ngoài cùng cấp Android/, không bị xóa khi gỡ app).
 *
 * Chức năng:
 *  - Danh sách preset model/SF2 với trạng thái: Chưa có / Đang tải / Đã có / Lỗi.
 *  - Nút tải + progress bar.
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

    var customUrl by remember { mutableStateOf("") }
    var customName by remember { mutableStateOf("") }
    var isCustomTypeModel by remember { mutableStateOf(true) }
    var customError by remember { mutableStateOf<String?>(null) }
    var customStatus by remember { mutableStateOf<String?>(null) }
    var downloadError by remember { mutableStateOf<String?>(null) }
    var refreshTick by remember { mutableStateOf(0) }

    var permissionGranted by remember { mutableStateOf(StorageAccess.hasStoragePermission(context)) }

    // Danh sách preset model
    var modelItems by remember {
        mutableStateOf(
            AssetRegistry.PRESET_MODELS.map { preset ->
                ModelItem(
                    name = preset.name,
                    displayName = preset.displayName,
                    sizeBytes = preset.sizeBytes,
                    defaultUrl = preset.defaultUrl,
                    status = if (AssetRegistry.isModelInstalled(context, preset.name)) "Đã có" else "Chưa có",
                    progress = 0f,
                )
            }
        )
    }

    // Danh sách preset soundfont
    var sf2Items by remember {
        mutableStateOf(
            AssetRegistry.PRESET_SOUNDFONTS.map { preset ->
                Sf2Item(
                    name = preset.name,
                    displayName = preset.displayName,
                    sizeBytes = preset.sizeBytes,
                    defaultUrl = preset.defaultUrl,
                    status = if (AssetRegistry.isSf2Installed(context, preset.name)) "Đã có" else "Chưa có",
                    progress = 0f,
                )
            }
        )
    }

    val updateModelItem: (String, (ModelItem) -> ModelItem) -> Unit = { name, transform ->
        modelItems = modelItems.map { if (it.name == name) transform(it) else it }
    }
    val updateSf2Item: (String, (Sf2Item) -> Sf2Item) -> Unit = { name, transform ->
        sf2Items = sf2Items.map { if (it.name == name) transform(it) else it }
    }

    // Poll quyền khi người dùng quay lại từ màn hình Cài đặt hệ thống.
    LaunchedEffect(Unit) {
        while (!permissionGranted) {
            delay(500)
            if (StorageAccess.hasStoragePermission(context)) {
                permissionGranted = true
            }
        }
    }

    LaunchedEffect(permissionGranted) {
        if (permissionGranted) {
            modelItems = modelItems.map { item ->
                if (item.status != "Đang tải" && AssetRegistry.isModelInstalled(context, item.name)) {
                    item.copy(status = "Đã có", progress = 1f)
                } else item
            }
            sf2Items = sf2Items.map { item ->
                if (item.status != "Đang tải" && AssetRegistry.isSf2Installed(context, item.name)) {
                    item.copy(status = "Đã có", progress = 1f)
                } else item
            }
            refreshTick++
        }
    }

    val installedModels = remember(refreshTick, permissionGranted) {
        AssetRegistry.listInstalledModels(context)
    }
    val installedSf2 = remember(refreshTick, permissionGranted) {
        AssetRegistry.listInstalledSoundfonts(context)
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

            downloadError?.let { err ->
                Text(
                    text = err,
                    color = StudioColors.Error,
                    fontSize = 11.sp,
                )
            }

            // ---- MODEL ----
            SectionTitle("MÔ HÌNH AI (ONNX)")
            modelItems.forEach { item ->
                PresetRow(
                    title = item.displayName,
                    subtitle = "${item.name} · ${formatSize(item.sizeBytes)}",
                    status = item.status,
                    progress = item.progress,
                    installEnabled = item.defaultUrl.isNotBlank() && permissionGranted,
                    onInstall = {
                        if (!permissionGranted) {
                            downloadError = "Hãy cấp quyền truy cập bộ nhớ trước khi tải."
                        } else if (item.defaultUrl.isBlank()) {
                            downloadError = "Chưa có link tải cho ${item.name}"
                        } else {
                            downloadError = null
                            updateModelItem(item.name) { it.copy(status = "Đang tải", progress = 0f) }
                            downloadManager.download(
                                url = item.defaultUrl,
                                destFile = File(AssetRegistry.modelsDir(context), item.name),
                                expectedSize = item.sizeBytes,
                                listener = object : AssetDownloadManager.Listener {
                                    override fun onStart(fileName: String, totalBytes: Long) {}
                                    override fun onProgress(downloaded: Long, totalBytes: Long) {
                                        val p = if (totalBytes > 0) downloaded.toFloat() / totalBytes else 0f
                                        updateModelItem(item.name) { it.copy(progress = p.coerceIn(0f, 1f)) }
                                    }
                                    override fun onSuccess(file: File) {
                                        updateModelItem(item.name) {
                                            it.copy(status = "Đã có", progress = 1f)
                                        }
                                        refreshTick++
                                    }
                                    override fun onFailure(error: String) {
                                        updateModelItem(item.name) {
                                            it.copy(status = "Lỗi: $error", progress = 0f)
                                        }
                                    }
                                },
                            )
                        }
                    },
                    onSelect = {
                        val file = File(AssetRegistry.modelsDir(context), item.name)
                        if (file.isFile && file.length() > 1024L) {
                            onModelSelected(file.absolutePath)
                        } else {
                            downloadError = "File ${item.name} chưa có trên máy."
                            updateModelItem(item.name) { it.copy(status = "Chưa có", progress = 0f) }
                        }
                    },
                    onDelete = {
                        val file = File(AssetRegistry.modelsDir(context), item.name)
                        AssetRegistry.deleteFile(file)
                        updateModelItem(item.name) {
                            it.copy(status = if (file.exists()) "Lỗi: không xoá được" else "Chưa có", progress = 0f)
                        }
                        refreshTick++
                    },
                )
            }

            // ---- SOUNDFONT ----
            SectionTitle("ÂM THANH (SF2 / SF3)")
            sf2Items.forEach { item ->
                PresetRow(
                    title = item.displayName,
                    subtitle = "${item.name} · ${formatSize(item.sizeBytes)}",
                    status = item.status,
                    progress = item.progress,
                    installEnabled = item.defaultUrl.isNotBlank() && permissionGranted,
                    onInstall = {
                        if (!permissionGranted) {
                            downloadError = "Hãy cấp quyền truy cập bộ nhớ trước khi tải."
                        } else if (item.defaultUrl.isBlank()) {
                            downloadError = "Chưa có link tải cho ${item.name}"
                        } else {
                            downloadError = null
                            updateSf2Item(item.name) { it.copy(status = "Đang tải", progress = 0f) }
                            downloadManager.download(
                                url = item.defaultUrl,
                                destFile = File(AssetRegistry.soundfontsDir(context), item.name),
                                expectedSize = item.sizeBytes,
                                listener = object : AssetDownloadManager.Listener {
                                    override fun onStart(fileName: String, totalBytes: Long) {}
                                    override fun onProgress(downloaded: Long, totalBytes: Long) {
                                        val p = if (totalBytes > 0) downloaded.toFloat() / totalBytes else 0f
                                        updateSf2Item(item.name) { it.copy(progress = p.coerceIn(0f, 1f)) }
                                    }
                                    override fun onSuccess(file: File) {
                                        updateSf2Item(item.name) {
                                            it.copy(status = "Đã có", progress = 1f)
                                        }
                                        refreshTick++
                                    }
                                    override fun onFailure(error: String) {
                                        updateSf2Item(item.name) {
                                            it.copy(status = "Lỗi: $error", progress = 0f)
                                        }
                                    }
                                },
                            )
                        }
                    },
                    onSelect = {
                        val file = File(AssetRegistry.soundfontsDir(context), item.name)
                        if (file.isFile && file.length() > 1024L) {
                            onSf2Selected(file.absolutePath)
                        } else {
                            downloadError = "File ${item.name} chưa có trên máy."
                            updateSf2Item(item.name) { it.copy(status = "Chưa có", progress = 0f) }
                        }
                    },
                    onDelete = {
                        val file = File(AssetRegistry.soundfontsDir(context), item.name)
                        AssetRegistry.deleteFile(file)
                        updateSf2Item(item.name) {
                            it.copy(status = if (file.exists()) "Lỗi: không xoá được" else "Chưa có", progress = 0f)
                        }
                        refreshTick++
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
                        customError = null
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
                        customError = null
                    },
                    label = { Text(text = "Tên file", color = StudioColors.TextSecondary) },
                    modifier = Modifier.width(120.dp),
                    singleLine = true,
                )
            }
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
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
                )
                Spacer(Modifier.width(8.dp))
                Button(
                    onClick = {
                        customError = null
                        customStatus = null
                        if (!permissionGranted) {
                            customError = "Hãy cấp quyền truy cập bộ nhớ trước khi tải."
                            return@Button
                        }
                        val url = customUrl.trim()
                        val rawName = customName.trim()
                        when {
                            url.isBlank() || !(url.startsWith("http://") || url.startsWith("https://")) -> {
                                customError = "URL không hợp lệ (phải bắt đầu bằng http:// hoặc https://)"
                            }
                            rawName.isBlank() || rawName == "." || rawName == ".." ||
                                rawName.contains('/') || rawName.contains('\\') ||
                                rawName.startsWith(".") -> {
                                customError = "Tên file không hợp lệ (không được chứa /, \\ hoặc bắt đầu bằng dấu chấm)"
                            }
                            else -> {
                                val destName = when {
                                    rawName.contains('.') -> rawName
                                    isCustomTypeModel -> "$rawName.onnx"
                                    else -> "$rawName.sf2"
                                }
                                val targetDir = if (isCustomTypeModel) {
                                    AssetRegistry.modelsDir(context)
                                } else {
                                    AssetRegistry.soundfontsDir(context)
                                }
                                val dest = File(targetDir, destName)
                                customStatus = "Đang tải $destName..."
                                downloadManager.download(
                                    url = url,
                                    destFile = dest,
                                    expectedSize = -1,
                                    listener = object : AssetDownloadManager.Listener {
                                        override fun onStart(fileName: String, totalBytes: Long) {
                                            customStatus = "Đang tải $fileName..."
                                        }
                                        override fun onProgress(downloaded: Long, totalBytes: Long) {
                                            if (totalBytes > 0) {
                                                val pct = ((downloaded * 100) / totalBytes).coerceIn(0, 100)
                                                customStatus = "Đang tải $destName... $pct%"
                                            }
                                        }
                                        override fun onSuccess(file: File) {
                                            customStatus = "Đã tải: ${file.name}"
                                            refreshTick++
                                        }
                                        override fun onFailure(error: String) {
                                            customStatus = null
                                            customError = error
                                        }
                                    },
                                )
                            }
                        }
                    },
                ) {
                    Text(text = "Tải", color = StudioColors.Background, fontWeight = FontWeight.Bold)
                }
            }
            customStatus?.let { msg ->
                Text(text = msg, color = StudioColors.Primary, fontSize = 11.sp)
            }
            customError?.let { err ->
                Text(text = err, color = StudioColors.Error, fontSize = 11.sp)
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
                        onDelete = {
                            AssetRegistry.deleteFile(file)
                            updateModelItem(file.name) {
                                it.copy(status = "Chưa có", progress = 0f)
                            }
                            refreshTick++
                        },
                    )
                }
                installedSf2.forEach { file ->
                    InstalledFileRow(
                        name = file.name,
                        size = formatSize(file.length()),
                        type = "SF2/SF3",
                        onOpen = { onSf2Selected(file.absolutePath) },
                        onDelete = {
                            AssetRegistry.deleteFile(file)
                            updateSf2Item(file.name) {
                                it.copy(status = "Chưa có", progress = 0f)
                            }
                            refreshTick++
                        },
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
        androidx.compose.foundation.layout.Box(
            modifier = Modifier.fillMaxWidth().height(1.dp).background(StudioColors.Border),
        )
    }
}

@Composable
private fun PresetRow(
    title: String,
    subtitle: String,
    status: String,
    progress: Float,
    onInstall: () -> Unit,
    onSelect: () -> Unit,
    onDelete: () -> Unit,
    installEnabled: Boolean = true,
) {
    val statusColor = when {
        status == "Đã có" -> StudioColors.Success
        status == "Đang tải" -> StudioColors.Primary
        status.startsWith("Lỗi") -> StudioColors.Error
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
            Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Text(text = title, color = StudioColors.TextPrimary, fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                Text(text = subtitle, color = StudioColors.TextSecondary, fontSize = 10.sp)
            }
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                Text(text = status, color = statusColor, fontSize = 10.sp, fontWeight = FontWeight.Bold)
                if (status == "Đang tải") {
                    CircularProgressIndicator(
                        progress = { progress.coerceIn(0f, 1f) },
                        color = StudioColors.Primary,
                        strokeWidth = 2.dp,
                        modifier = Modifier.size(14.dp),
                    )
                }
            }
        }
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            Button(
                onClick = {
                    if (status == "Đã có") onSelect() else onInstall()
                },
                enabled = status != "Đang tải" && (status == "Đã có" || installEnabled),
            ) {
                Text(
                    text = if (status == "Đã có") "Chọn" else "Tải",
                    color = StudioColors.Background,
                    fontWeight = FontWeight.Bold,
                )
            }
            if (status == "Đã có") {
                IconButton(onClick = onDelete) {
                    TrashIcon(color = StudioColors.Error, size = 18.dp)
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
    if (bytes <= 0) return "—"
    val units = listOf("B", "KB", "MB", "GB")
    var size = bytes.toDouble()
    var unitIdx = 0
    while (size >= 1024 && unitIdx < units.size - 1) {
        size /= 1024
        unitIdx++
    }
    return "${"%.1f".format(size)} ${units[unitIdx]}"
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

private data class ModelItem(
    val name: String,
    val displayName: String,
    val sizeBytes: Long,
    val defaultUrl: String,
    var status: String,
    var progress: Float,
)

private data class Sf2Item(
    val name: String,
    val displayName: String,
    val sizeBytes: Long,
    val defaultUrl: String,
    var status: String,
    var progress: Float,
)
