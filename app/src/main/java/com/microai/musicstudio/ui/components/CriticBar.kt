package com.microai.musicstudio.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.microai.musicstudio.ui.StudioColors

/**
 * Single-row Critic metric card (#15151C, rounded 12dp, padding 10dp).
 * Displays "—" instead of "0/100" when score == 0f to avoid confusion.
 */
@Composable
fun CriticBar(
    score: Float,
    notes: Int,
    durationSec: Float,
    instrument: String,
    keyName: String,
    modifier: Modifier = Modifier,
) {
    val scoreText = if (score > 0f) "${"%.0f".format(score)}/100" else "—"
    val scoreColor = when {
        score <= 0f -> StudioColors.TextMuted
        score >= 78f -> StudioColors.Success
        score >= 60f -> StudioColors.Warning
        else -> StudioColors.Error
    }

    val shape = RoundedCornerShape(12.dp)
    Row(
        modifier = modifier
            .fillMaxWidth()
            .clip(shape)
            .background(StudioColors.Surface)
            .border(1.dp, StudioColors.Border.copy(alpha = 0.6f), shape)
            .padding(horizontal = 10.dp, vertical = 9.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        MetricChip(color = scoreColor, text = scoreText) {
            AwardBadgeIcon(color = scoreColor, size = 13.dp)
        }
        MetricChip(color = StudioColors.Primary, text = if (notes > 0) "$notes nốt" else "—") {
            MusicNoteMiniIcon(color = StudioColors.Primary, size = 13.dp)
        }
        MetricChip(
            color = StudioColors.TextSecondary,
            text = if (durationSec > 0f) "${"%.1f".format(durationSec)}s" else "—",
        ) {
            ClockMiniIcon(color = StudioColors.TextSecondary, size = 13.dp)
        }
        MetricChip(
            color = StudioColors.Secondary,
            text = "${instrument.replaceFirstChar { it.uppercase() }} $keyName",
        ) {
            PianoKeysMiniIcon(color = StudioColors.Secondary, size = 13.dp)
        }
    }
}

@Composable
private fun MetricChip(
    color: Color,
    text: String,
    icon: @Composable () -> Unit,
) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        modifier = Modifier
            .clip(RoundedCornerShape(8.dp))
            .background(color.copy(alpha = 0.10f))
            .padding(horizontal = 7.dp, vertical = 4.dp),
    ) {
        icon()
        Spacer(Modifier.width(4.dp))
        Text(
            text = text,
            color = color,
            fontSize = 11.sp,
            fontWeight = FontWeight.SemiBold,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
    }
}
