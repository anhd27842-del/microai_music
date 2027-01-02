package com.microai.musicstudio.ui.sheets

import android.content.Context
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.microai.musicstudio.ui.StudioColors
import com.microai.musicstudio.ui.components.EngineModeSelector
import java.io.File

/**
 * Bottom Sheet "Cài đặt ⚙️": chọn engine mode, định nghĩa số lượng token, quản lý sf2,
 * và xuất file WAV.
 *
 * Chức năng:
 *  - Chọn Engine Mode: AI Model (.onnx) hoặc Python thuần.
 *  - Hiển thị trạng thái model (đã cài / chưa cài).
 *  - Số lượng token tối đa (maxNewTokens) để tối ưu cho thiết bị yếu/mạnh.
 *  - Chọn file SoundFont (.sf2/.sf3) từ thư mục music_model/.
 *  - Xuất MIDI sang WAV (Downloads/MicroAI Studio/).
 *  - Kiểm tra / tải lại model ONNX.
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
    onDismiss: () -> Unit,
) {
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    var tokensText by remember { mutableStateOf(maxNewTokens.toString()) }
    val sf2File = sf2FilePath?.let { File(it) }
    val sf2Exists = sf2File != null && sf2File.isFile && sf2File.length() > 1024L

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
                text = "Cấu hình engine, file tài nguyên và xuất audio.",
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

            // ---- Footer ----
            Text(
                text = "MicroAI Music Studio · Dark Studio Pro",
                color = StudioColors.TextSecondary.copy(alpha = 0.6f),
                fontSize = 10.sp,
            )
        }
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

private fun formatSize(bytes: Long): String {
    if (bytes >= 1_000_000_000L) return "${bytes / 1_000_000_000L} GB"
    if (bytes >= 1_000_000L) return "${bytes / 1_000_000L} MB"
    if (bytes >= 1_000L) return "${bytes / 1_000L} KB"
    return "$bytes B"
}
