package com.microai.musicstudio.ui.sheets

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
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
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.microai.musicstudio.ui.StudioColors

data class MixTrackUi(
    val name: String,
    val volume: Int,
    val pan: Int,
    val notes: Int = 0,
    val color: Color = StudioColors.Primary,
)

private fun trackNoteVi(name: String): String = when (name.lowercase()) {
    "melody" -> "Giai điệu chính — nên giữ âm lượng nổi nhất."
    "vocalguide" -> "Bè hướng dẫn giọng hát — giúp dễ bắt nhịp hát theo."
    "counter" -> "Bè đối âm — chạy ngược chiều để bản nhạc dày hơn."
    "comp" -> "Hợp âm đệm — giữ nền hoà âm cho bài nhạc."
    "bass" -> "Âm trầm (Bass) — tạo độ chắc & nhịp sâu."
    "arp" -> "Rải hợp âm (Arpeggio) — tạo chuyển động mềm."
    "pad" -> "Nền không gian (Pad) — làm ấm và đầy hậu cảnh."
    "drums" -> "Bộ trống — giữ tiết tấu (kick/snare/hi-hat)."
    else -> "Bè phối nhạc bổ sung."
}

fun defaultMixTracks(): List<MixTrackUi> = listOf(
    MixTrackUi("Melody", 112, 64, color = StudioColors.TrackMelody),
    MixTrackUi("Counter", 82, 46, color = StudioColors.TrackCounter),
    MixTrackUi("Comp", 84, 42, color = StudioColors.TrackComp),
    MixTrackUi("Bass", 102, 64, color = StudioColors.TrackBass),
    MixTrackUi("Arp", 72, 88, color = StudioColors.TrackArp),
    MixTrackUi("Pad", 64, 78, color = StudioColors.TrackPad),
    MixTrackUi("Drums", 96, 64, color = StudioColors.TrackDrum),
)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MixSheet(
    tracks: List<MixTrackUi>,
    onVolumeChange: (String, Int) -> Unit,
    onPanChange: (String, Int) -> Unit,
    onDismiss: () -> Unit,
) {
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)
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
                .padding(horizontal = 16.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Text(
                text = "BÀN PHỐI ÂM (MIXER)",
                color = StudioColors.TextPrimary,
                fontSize = 14.sp,
                fontWeight = FontWeight.Bold,
                letterSpacing = 1.4.sp,
            )
            Text(
                text = "Kéo thanh Âm lượng (CC7) từ 0–127 và Trái/Phải (Pan CC10: 0 = trái, 64 = giữa, 127 = phải).",
                color = StudioColors.TextSecondary,
                fontSize = 11.sp,
            )

            tracks.forEach { tr ->
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(12.dp))
                        .background(StudioColors.SurfaceElevated)
                        .padding(horizontal = 12.dp, vertical = 8.dp),
                ) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                        ) {
                            Spacer(
                                modifier = Modifier
                                    .clip(RoundedCornerShape(2.dp))
                                    .background(tr.color)
                                    .height(10.dp)
                                    .padding(horizontal = 5.dp)
                            )
                            Text(
                                text = tr.name,
                                color = StudioColors.TextPrimary,
                                fontSize = 12.sp,
                                fontWeight = FontWeight.SemiBold,
                            )
                        }
                        Text(
                            text = "Âm ${tr.volume} · Pan ${tr.pan}" + if (tr.notes > 0) " · ${tr.notes} nốt" else "",
                            color = StudioColors.TextSecondary,
                            fontSize = 10.sp,
                        )
                    }
                    Text(
                        text = trackNoteVi(tr.name),
                        color = StudioColors.TextMuted,
                        fontSize = 10.sp,
                        modifier = Modifier.padding(top = 2.dp, bottom = 4.dp),
                    )

                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("Âm lượng", color = StudioColors.TextMuted, fontSize = 9.sp, modifier = Modifier.padding(end = 6.dp))
                        Slider(
                            value = tr.volume.toFloat(),
                            onValueChange = { onVolumeChange(tr.name, it.toInt()) },
                            valueRange = 0f..127f,
                            colors = SliderDefaults.colors(
                                thumbColor = tr.color,
                                activeTrackColor = tr.color,
                                inactiveTrackColor = StudioColors.Border,
                            ),
                            modifier = Modifier.weight(1f).height(28.dp),
                        )
                    }
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("Trái/Phải", color = StudioColors.TextMuted, fontSize = 9.sp, modifier = Modifier.padding(end = 6.dp))
                        Slider(
                            value = tr.pan.toFloat(),
                            onValueChange = { onPanChange(tr.name, it.toInt()) },
                            valueRange = 0f..127f,
                            colors = SliderDefaults.colors(
                                thumbColor = StudioColors.Secondary,
                                activeTrackColor = StudioColors.Secondary,
                                inactiveTrackColor = StudioColors.Border,
                            ),
                            modifier = Modifier.weight(1f).height(28.dp),
                        )
                    }
                }
            }
            Spacer(Modifier.height(18.dp))
        }
    }
}
