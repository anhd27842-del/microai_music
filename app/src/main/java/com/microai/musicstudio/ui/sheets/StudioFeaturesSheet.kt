package com.microai.musicstudio.ui.sheets

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.microai.musicstudio.ui.StudioColors
import com.microai.musicstudio.ui.components.EngineModeSelector

data class StudioToolsState(
    val harmonicIntent: String = "uplifting",
    val emotionalArc: String = "hero_journey",
    val counterpointEnabled: Boolean = false,
    val vocalGuideEnabled: Boolean = false,
    val coverStyle: String = "none",
    val ambientMode: Boolean = false,
    val loopStingerMode: String = "full",
    val explainWhyMode: Boolean = false,
    val privacyMode: Boolean = true,
    val cloudOffload: Boolean = false,
    val activeProfile: String = "default",
    val lyricsText: String = "",
    val batteryPct: Int? = null,
    val isCharging: Boolean = false,
    val thermalStatus: String = "NOMINAL",
    val lastExplainText: String? = null,
    val abCompareSummary: String? = null,
    val midiDiffSummary: String? = null,
    val learningCurvePath: String? = null,
    val criticRounds: Int = 0,
)

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
fun StudioFeaturesSheet(
    tools: StudioToolsState,
    useAiModel: Boolean,
    aiModelAvailable: Boolean,
    hasTrack: Boolean,
    hasPrevTrack: Boolean,
    onSelectEngineMode: (Boolean) -> Unit,
    onUpdateTools: (StudioToolsState) -> Unit,
    onShareMidi: () -> Unit,
    onCompareAB: () -> Unit,
    onDiffMidi: () -> Unit,
    onExportDashboardPng: () -> Unit,
    onScheduleBackgroundJob: () -> Unit,
    onExplainCurrent: () -> Unit,
    onDismiss: () -> Unit,
) {
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    var lyricsInput by remember(tools.lyricsText) { mutableStateOf(tools.lyricsText) }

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
                .padding(horizontal = 16.dp, vertical = 6.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text(
                text = "CÀI ĐẶT, PHÒNG LAB & HƯỚNG DẪN",
                color = StudioColors.TextPrimary,
                fontSize = 14.sp,
                fontWeight = FontWeight.Bold,
                letterSpacing = 1.2.sp,
            )

            // ---- Chọn nguồn sinh nhạc ----
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(12.dp))
                    .background(StudioColors.SurfaceElevated)
                    .border(1.dp, StudioColors.Border, RoundedCornerShape(12.dp))
                    .padding(12.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                Text("NGUỒN SINH NHẠC", color = StudioColors.Primary, fontSize = 10.sp, fontWeight = FontWeight.Bold, letterSpacing = 1.sp)
                EngineModeSelector(
                    useAiModel = useAiModel,
                    aiModelAvailable = aiModelAvailable,
                    onSelectMode = onSelectEngineMode,
                )
                Text(
                    text = if (useAiModel) {
                        "Đang chọn AI Model (ONNX): Dùng model ONNX trong thư mục music_model/models/. Nếu thiếu hoặc lỗi model, app sẽ báo lỗi rõ ràng."
                    } else {
                        "Đang chọn Python thuần: Dùng thuật toán hoà âm & phối khí offline siêu nhanh, không cần file model nặng."
                    },
                    color = StudioColors.TextSecondary,
                    fontSize = 10.sp,
                )
            }

            // ---- HƯỚNG DẪN SỬ DỤNG ----
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(12.dp))
                    .background(StudioColors.Secondary.copy(alpha = 0.08f))
                    .border(1.dp, StudioColors.Secondary.copy(alpha = 0.35f), RoundedCornerShape(12.dp))
                    .padding(12.dp),
                verticalArrangement = Arrangement.spacedBy(5.dp),
            ) {
                Text("HƯỚNG DẪN SỬ DỤNG NHANH", color = StudioColors.Secondary, fontSize = 10.sp, fontWeight = FontWeight.Bold, letterSpacing = 1.sp)
                GuideItem("1. Chọn nguồn nhạc", "Chọn 'AI Model (ONNX)' để chạy mô hình AI thật hoặc 'Python thuần' để tạo nhanh offline. Tải model/SF2 trong Trạm tài nguyên 📦.")
                GuideItem("2. Chỉnh thông số", "Bấm 5 chip trên đầu màn hình: Cảm xúc, Tông, Tốc độ BPM, Nhạc cụ và Nhịp điệu.")
                GuideItem("3. Tạo & nghe nhạc", "Bấm 'SINH 8S'. Khi phát, thanh playhead chạy qua nốt nào sẽ phát ra hạt bụi sáng bay lên theo đúng màu của bè nhạc đó.")
                GuideItem("4. Biến tấu & kéo dài", "'BIẾN TẤU' tạo phiên bản mới theo DNA giai điệu gốc. 'KÉO DÀI' nối thêm 8 giây.")
                GuideItem("5. Phối âm & lưu", "Mở icon Mixer góc phải để chỉnh Âm lượng/Trái-Phải cho từng bè. Bấm 'LƯU MIDI' hoặc 'Chia sẻ MIDI' để xuất file.")
                GuideItem("6. Ý nghĩa màu nốt", "Tím = Giai điệu · Hồng = Giọng hát · Xanh cyan = Bass · Xanh lá = Arp · Cam = Trống.")
            }

            // ---- Trạng thái thiết bị & OS Guard ----
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(12.dp))
                    .background(StudioColors.SurfaceElevated)
                    .border(1.dp, StudioColors.Border, RoundedCornerShape(12.dp))
                    .padding(12.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Text("BẢO VỆ THIẾT BỊ & CHIA SẺ", color = StudioColors.TextMuted, fontSize = 10.sp, letterSpacing = 1.sp)
                Text(
                    text = "Tự theo dõi pin (BatteryManager) và nhiệt độ CPU. Khi máy nóng hoặc pin dưới 20%, app tự giảm độ dài sinh nhạc để bảo vệ máy.",
                    color = StudioColors.TextMuted,
                    fontSize = 10.sp,
                )
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    val batStr = tools.batteryPct?.let { "$it%${if (tools.isCharging) " (Đang sạc)" else ""}" } ?: "Không rõ"
                    Text("Pin: $batStr", color = StudioColors.TextPrimary, fontSize = 11.sp)
                    val thColor = when (tools.thermalStatus) {
                        "NOMINAL", "LIGHT" -> StudioColors.Success
                        "MODERATE" -> StudioColors.Warning
                        else -> StudioColors.Error
                    }
                    val thVi = when (tools.thermalStatus) {
                        "NOMINAL" -> "Mát mẻ"
                        "LIGHT" -> "Ấm nhẹ"
                        "MODERATE" -> "Hơi nóng"
                        "SEVERE" -> "Nóng"
                        else -> tools.thermalStatus
                    }
                    Text("Nhiệt độ: $thVi", color = thColor, fontSize = 11.sp, fontWeight = FontWeight.SemiBold)
                }
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
                    SmallActionPill("Chia sẻ MIDI", hasTrack, StudioColors.Secondary, Modifier.weight(1f), onShareMidi)
                    SmallActionPill("Tạo nền khi sạc", true, StudioColors.Primary, Modifier.weight(1f), onScheduleBackgroundJob)
                }
            }

            // ---- #1 Ý định hài hòa ----
            ChipSelectSection(
                title = "#1 Ý ĐỊNH HÀI HÒA",
                note = "Định hướng màu sắc hợp âm cho cả bản nhạc (tươi sáng, hoài niệm, căng thẳng, mơ mộng, kết tròn).",
                options = listOf(
                    "uplifting" to "Tươi sáng",
                    "nostalgic" to "Hoài niệm",
                    "tense" to "Căng thẳng",
                    "dreamy" to "Mơ mộng",
                    "resolving" to "Trọn vẹn",
                ),
                selected = tools.harmonicIntent,
                accent = StudioColors.Primary,
            ) { onUpdateTools(tools.copy(harmonicIntent = it)) }

            // ---- #3 Cung cảm xúc ----
            ChipSelectSection(
                title = "#3 CUNG CẢM XÚC (ENERGY ARC)",
                note = "Điều khiển độ mạnh nhẹ (cao trào) từ đầu tới cuối bài nhạc.",
                options = listOf(
                    "hero_journey" to "Cao trào giữa",
                    "rise" to "Tăng dần",
                    "fall" to "Lắng dần",
                    "wave" to "Lượn sóng",
                    "flat" to "Đều đặn",
                ),
                selected = tools.emotionalArc,
                accent = StudioColors.Secondary,
            ) { onUpdateTools(tools.copy(emotionalArc = it)) }

            // ---- #14 Chuyển đổi phong cách cover ----
            ChipSelectSection(
                title = "#14 CHUYỂN PHONG CÁCH COVER",
                note = "Đổi nhịp, độ swing, BPM và nhạc cụ theo thể loại chọn sẵn.",
                options = listOf(
                    "none" to "Giữ gốc",
                    "lofi" to "Lo-fi",
                    "jazz" to "Jazz",
                    "rock" to "Rock",
                    "edm" to "EDM",
                    "orchestral" to "Giao hưởng",
                    "acoustic" to "Acoustic",
                ),
                selected = tools.coverStyle,
                accent = StudioColors.Warning,
            ) { onUpdateTools(tools.copy(coverStyle = it)) }

            // ---- #22 Vòng lặp & Âm thanh ngắn ----
            ChipSelectSection(
                title = "#22 ĐỊNH DẠNG (BÀI ĐẦY ĐỦ / LOOP / STINGER)",
                note = "Loop: cắt gọn chẵn ô nhịp để lặp liền mạch. Stinger: đoạn kết/nhấn ngắn dưới 8 phách.",
                options = listOf(
                    "full" to "Đầy đủ",
                    "loop" to "Vòng lặp",
                    "stinger" to "Đoạn ngắn",
                ),
                selected = tools.loopStingerMode,
                accent = StudioColors.Success,
            ) { onUpdateTools(tools.copy(loopStingerMode = it)) }

            // ---- #19 Hồ sơ người dùng ----
            ChipSelectSection(
                title = "#19 HỒ SƠ NGƯỜI DÙNG",
                note = "Lưu lịch sử tạo nhạc riêng trong SQLite Room theo từng phong cách người dùng.",
                options = listOf(
                    "default" to "Mặc định",
                    "producer" to "Producer",
                    "student" to "Học tập",
                    "ambient_creator" to "Ambient",
                ),
                selected = tools.activeProfile,
                accent = StudioColors.TrackCounter,
            ) { onUpdateTools(tools.copy(activeProfile = it)) }

            // ---- #20 Giai điệu nhận biết lời bài hát ----
            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text("#20 GIAI ĐIỆU THEO LỜI BÀI HÁT", color = StudioColors.TextMuted, fontSize = 10.sp, letterSpacing = 1.sp)
                Text(
                    text = "Nhập 1 câu lời bài hát để app điều chỉnh độ dài và điểm nhấn nốt theo số âm tiết.",
                    color = StudioColors.TextMuted,
                    fontSize = 10.sp,
                )
                OutlinedTextField(
                    value = lyricsInput,
                    onValueChange = {
                        lyricsInput = it
                        onUpdateTools(tools.copy(lyricsText = it))
                    },
                    placeholder = { Text("Ví dụ: Đêm nay mưa rơi bên hiên nhà...", color = StudioColors.TextMuted, fontSize = 11.sp) },
                    singleLine = true,
                    colors = OutlinedTextFieldDefaults.colors(
                        focusedBorderColor = StudioColors.Primary,
                        unfocusedBorderColor = StudioColors.Border,
                        focusedTextColor = StudioColors.TextPrimary,
                        unfocusedTextColor = StudioColors.TextPrimary,
                    ),
                    modifier = Modifier.fillMaxWidth(),
                )
            }

            // ---- Các công tắc nâng cao có chú thích ----
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(12.dp))
                    .background(StudioColors.SurfaceElevated)
                    .padding(horizontal = 12.dp, vertical = 8.dp),
                verticalArrangement = Arrangement.spacedBy(4.dp),
            ) {
                FeatureToggleRow(
                    title = "#6 AI Đối âm riêng",
                    note = "Tạo thêm bè phụ đi ngược chiều giai điệu chính cho bản nhạc dày hơn.",
                    checked = tools.counterpointEnabled,
                ) { onUpdateTools(tools.copy(counterpointEnabled = it)) }

                FeatureToggleRow(
                    title = "#13 Bè hướng dẫn giọng hát",
                    note = "Thêm track VocalGuide dịu nhẹ kèm chỗ lấy hơi giúp dễ hát theo.",
                    checked = tools.vocalGuideEnabled,
                ) { onUpdateTools(tools.copy(vocalGuideEnabled = it)) }

                FeatureToggleRow(
                    title = "#23 Chế độ môi trường (Ambient)",
                    note = "Bỏ tiếng trống, kéo dài nốt êm ái phù hợp thư giãn, ngủ, học bài.",
                    checked = tools.ambientMode,
                ) { onUpdateTools(tools.copy(ambientMode = it)) }

                FeatureToggleRow(
                    title = "#24 Giải thích lý do chọn nốt",
                    note = "Hiển thị lời giải thích tiếng Việt vì sao AI chọn tông, nhịp và cấu trúc đó.",
                    checked = tools.explainWhyMode,
                ) { onUpdateTools(tools.copy(explainWhyMode = it)) }

                FeatureToggleRow(
                    title = "#25 Chế độ riêng tư (Offline)",
                    note = "Khoá hoàn toàn gửi dữ liệu ra ngoài, chỉ xử lý nội bộ trên điện thoại.",
                    checked = tools.privacyMode,
                ) { onUpdateTools(tools.copy(privacyMode = it, cloudOffload = if (it) false else tools.cloudOffload)) }

                FeatureToggleRow(
                    title = "#11 Giảm tải đám mây",
                    note = "Cho phép xếp hàng tác vụ nặng nếu sau này kết nối máy chủ riêng.",
                    checked = tools.cloudOffload,
                ) { onUpdateTools(tools.copy(cloudOffload = it, privacyMode = if (it) false else tools.privacyMode)) }
            }

            // ---- Công cụ phân tích nhanh ----
            Text("CÔNG CỤ SO SÁNH & PHÂN TÍCH", color = StudioColors.TextMuted, fontSize = 10.sp, letterSpacing = 1.sp)
            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                SmallActionPill("#7 So sánh A/B", hasPrevTrack && hasTrack, StudioColors.Primary, onClick = onCompareAB)
                SmallActionPill("#16 So sánh MIDI", hasPrevTrack && hasTrack, StudioColors.Secondary, onClick = onDiffMidi)
                SmallActionPill("#18 Xuất biểu đồ PNG", true, StudioColors.Success, onClick = onExportDashboardPng)
                SmallActionPill("#24 Giải thích bài", hasTrack, StudioColors.Warning, onClick = onExplainCurrent)
            }

            tools.abCompareSummary?.let { InfoBox("KẾT QUẢ SO SÁNH A/B", it, StudioColors.Primary) }
            tools.midiDiffSummary?.let { InfoBox("KHÁC BIỆT MIDI", it, StudioColors.Secondary) }
            tools.lastExplainText?.let { InfoBox("GIẢI THÍCH LÝ DO", it, StudioColors.Warning) }
            tools.learningCurvePath?.let { InfoBox("ĐÃ XUẤT BIỂU ĐỒ PNG", "Đường dẫn: $it", StudioColors.Success) }

            Spacer(Modifier.height(18.dp))
        }
    }
}

@Composable
private fun GuideItem(title: String, detail: String) {
    Column {
        Text(title, color = StudioColors.TextPrimary, fontSize = 11.sp, fontWeight = FontWeight.SemiBold)
        Text(detail, color = StudioColors.TextSecondary, fontSize = 10.sp)
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun ChipSelectSection(
    title: String,
    note: String,
    options: List<Pair<String, String>>,
    selected: String,
    accent: Color,
    onSelect: (String) -> Unit,
) {
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text(title, color = StudioColors.TextMuted, fontSize = 10.sp, letterSpacing = 1.sp)
        Text(note, color = StudioColors.TextMuted, fontSize = 10.sp)
        FlowRow(
            horizontalArrangement = Arrangement.spacedBy(6.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            options.forEach { (value, label) ->
                val isSel = value == selected
                Box(
                    modifier = Modifier
                        .clip(RoundedCornerShape(14.dp))
                        .background(if (isSel) accent.copy(alpha = 0.22f) else StudioColors.SurfaceElevated)
                        .border(1.dp, if (isSel) accent else StudioColors.Border, RoundedCornerShape(14.dp))
                        .clickable { onSelect(value) }
                        .padding(horizontal = 10.dp, vertical = 5.dp),
                ) {
                    Text(
                        text = label,
                        color = if (isSel) accent else StudioColors.TextSecondary,
                        fontSize = 11.sp,
                        fontWeight = if (isSel) FontWeight.SemiBold else FontWeight.Normal,
                    )
                }
            }
        }
    }
}

@Composable
private fun FeatureToggleRow(
    title: String,
    note: String,
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit,
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 3.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(modifier = Modifier.weight(1f).padding(end = 8.dp)) {
            Text(title, color = StudioColors.TextPrimary, fontSize = 12.sp, fontWeight = FontWeight.Medium)
            Text(note, color = StudioColors.TextMuted, fontSize = 10.sp)
        }
        Switch(
            checked = checked,
            onCheckedChange = onCheckedChange,
            colors = SwitchDefaults.colors(
                checkedThumbColor = StudioColors.TextPrimary,
                checkedTrackColor = StudioColors.Primary,
                uncheckedThumbColor = StudioColors.TextSecondary,
                uncheckedTrackColor = StudioColors.Border,
            ),
        )
    }
}

@Composable
private fun SmallActionPill(
    label: String,
    enabled: Boolean,
    accent: Color,
    modifier: Modifier = Modifier,
    onClick: () -> Unit,
) {
    Box(
        modifier = modifier
            .clip(RoundedCornerShape(12.dp))
            .background(if (enabled) accent.copy(alpha = 0.14f) else StudioColors.SurfaceElevated)
            .border(1.dp, if (enabled) accent.copy(alpha = 0.65f) else StudioColors.Border, RoundedCornerShape(12.dp))
            .clickable(enabled = enabled, onClick = onClick)
            .padding(horizontal = 10.dp, vertical = 7.dp),
        contentAlignment = Alignment.Center,
    ) {
        Text(
            text = label,
            color = if (enabled) accent else StudioColors.TextMuted,
            fontSize = 11.sp,
            fontWeight = FontWeight.SemiBold,
        )
    }
}

@Composable
private fun InfoBox(title: String, body: String, accent: Color) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(10.dp))
            .background(accent.copy(alpha = 0.08f))
            .border(1.dp, accent.copy(alpha = 0.35f), RoundedCornerShape(10.dp))
            .padding(10.dp),
        verticalArrangement = Arrangement.spacedBy(3.dp),
    ) {
        Text(title, color = accent, fontSize = 9.sp, fontWeight = FontWeight.Bold, letterSpacing = 1.sp)
        Text(body, color = StudioColors.TextPrimary, fontSize = 11.sp)
    }
}
