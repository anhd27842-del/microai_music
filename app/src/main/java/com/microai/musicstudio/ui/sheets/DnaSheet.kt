package com.microai.musicstudio.ui.sheets

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.microai.musicstudio.ui.StudioColors

data class MotifDnaUi(
    val fingerprint: String = "",
    val length: Int = 0,
    val totalBeats: Float = 0f,
    val intervals: List<Int> = emptyList(),
)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DnaSheet(
    dna: MotifDnaUi,
    onVaryWithDna: (String) -> Unit,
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
                .padding(horizontal = 16.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text(
                text = "DNA GIAI ĐIỆU (MOTIF)",
                color = StudioColors.TextPrimary,
                fontSize = 14.sp,
                fontWeight = FontWeight.Bold,
                letterSpacing = 1.4.sp,
            )
            Text(
                text = "Ghi chú: DNA là dấu vân tay giai điệu gồm chuỗi quãng nhảy giữa các nốt. Dùng DNA để tạo biến thể giữ chất nhạc gốc mà không bị lặp.",
                color = StudioColors.TextSecondary,
                fontSize = 11.sp,
            )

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
                ) {
                    Text("MÃ VÂN TAY", color = StudioColors.TextMuted, fontSize = 10.sp, letterSpacing = 1.sp)
                    Text("${dna.length} nốt · ${"%.1f".format(dna.totalBeats)} phách", color = StudioColors.Secondary, fontSize = 10.sp)
                }
                Text(
                    text = dna.fingerprint.ifBlank { "Chưa có bản nhạc nào được phân tích" },
                    color = StudioColors.Primary,
                    fontFamily = FontFamily.Monospace,
                    fontSize = 13.sp,
                    fontWeight = FontWeight.SemiBold,
                )
            }

            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(12.dp))
                    .background(StudioColors.PianoRollBg)
                    .border(1.dp, StudioColors.Border, RoundedCornerShape(12.dp))
                    .padding(12.dp),
            ) {
                Text("ĐƯỜNG CONG QUÃNG NỐT", color = StudioColors.TextMuted, fontSize = 10.sp, letterSpacing = 1.sp)
                Spacer(Modifier.height(6.dp))
                IntervalContourGraph(
                    intervals = dna.intervals,
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(64.dp),
                )
                Spacer(Modifier.height(6.dp))
                Text(
                    text = if (dna.intervals.isEmpty()) "—" else "Chênh lệch nửa cung: " + dna.intervals.joinToString("  "),
                    color = StudioColors.TextSecondary,
                    fontFamily = FontFamily.Monospace,
                    fontSize = 10.sp,
                )
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Box(
                    modifier = Modifier
                        .weight(1f)
                        .height(48.dp)
                        .clip(RoundedCornerShape(16.dp))
                        .background(StudioColors.PrimaryGradient)
                        .clickable {
                            onVaryWithDna("invert")
                            onDismiss()
                        },
                    contentAlignment = Alignment.Center,
                ) {
                    Text("Biến tấu theo DNA", color = StudioColors.TextPrimary, fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                }
                Box(
                    modifier = Modifier
                        .height(48.dp)
                        .clip(RoundedCornerShape(16.dp))
                        .background(StudioColors.SurfaceElevated)
                        .border(1.dp, StudioColors.Border, RoundedCornerShape(16.dp))
                        .clickable {
                            onVaryWithDna("retrograde")
                            onDismiss()
                        }
                        .padding(horizontal = 14.dp),
                    contentAlignment = Alignment.Center,
                ) {
                    Text("Đảo ngược", color = StudioColors.Secondary, fontSize = 12.sp, fontWeight = FontWeight.Medium)
                }
            }
            Spacer(Modifier.height(16.dp))
        }
    }
}

@Composable
private fun IntervalContourGraph(intervals: List<Int>, modifier: Modifier = Modifier) {
    Canvas(modifier = modifier) {
        if (intervals.isEmpty()) {
            drawLine(
                color = StudioColors.Border,
                start = Offset(0f, size.height / 2f),
                end = Offset(size.width, size.height / 2f),
                strokeWidth = 2f,
            )
            return@Canvas
        }
        val pts = mutableListOf(0)
        intervals.forEach { pts.add(pts.last() + it) }
        val minV = (pts.minOrNull() ?: 0).toFloat()
        val maxV = (pts.maxOrNull() ?: 1).toFloat()
        val span = (maxV - minV).coerceAtLeast(1f)
        val dx = if (pts.size > 1) size.width / (pts.size - 1) else size.width

        val path = Path()
        pts.forEachIndexed { i, v ->
            val x = i * dx
            val y = size.height - ((v - minV) / span) * (size.height - 12f) - 6f
            if (i == 0) path.moveTo(x, y) else path.lineTo(x, y)
            drawCircle(StudioColors.Secondary, radius = 3.dp.toPx(), center = Offset(x, y))
        }
        drawPath(
            path = path,
            color = StudioColors.Primary,
            style = Stroke(width = 2.2.dp.toPx(), cap = StrokeCap.Round, join = StrokeJoin.Round),
        )
    }
}
