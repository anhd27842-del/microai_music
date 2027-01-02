package com.microai.musicstudio.ui.components

import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.microai.musicstudio.ui.StudioColors

/**
 * 2x2 Action Buttons Grid (height 56dp, corner radius 20dp):
 * Row 1: SINH 8S (gradient purple->indigo) | BIẾN TẤU (purple border)
 * Row 2: KÉO DÀI (outlined) | LƯU MIDI (outlined)
 */
@Composable
fun ActionButtonsGrid(
    isGenerating: Boolean,
    hasTrack: Boolean,
    onGenerate: () -> Unit,
    onGenerateAi: () -> Unit,
    onVary: () -> Unit,
    onExtend: () -> Unit,
    onSave: () -> Unit,
    onExportWav: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            StudioActionButton(
                text = if (isGenerating) "Đang tạo..." else "SINH 8S",
                backgroundBrush = StudioColors.PrimaryGradient,
                borderColor = Color.Transparent,
                textColor = StudioColors.TextPrimary,
                enabled = !isGenerating,
                modifier = Modifier.weight(1f),
                onClick = onGenerate,
            ) {
                if (isGenerating) {
                    CircularProgressIndicator(
                        color = StudioColors.TextPrimary,
                        strokeWidth = 2.dp,
                        modifier = Modifier.size(18.dp),
                    )
                } else {
                    SparkleGenIcon(color = StudioColors.TextPrimary, size = 20.dp)
                }
            }

            StudioActionButton(
                text = "BIẾN TẤU",
                backgroundBrush = Brush.horizontalGradient(
                    listOf(StudioColors.Surface, StudioColors.SurfaceElevated)
                ),
                borderColor = StudioColors.Primary.copy(alpha = 0.7f),
                textColor = StudioColors.TextPrimary,
                enabled = !isGenerating,
                modifier = Modifier.weight(1f),
                onClick = onVary,
            ) {
                VaryLoopIcon(color = StudioColors.Primary, size = 20.dp)
            }
        }

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            StudioActionButton(
                text = "KÉO DÀI",
                backgroundBrush = Brush.horizontalGradient(
                    listOf(StudioColors.Surface, StudioColors.Surface)
                ),
                borderColor = StudioColors.Border,
                textColor = StudioColors.TextPrimary,
                enabled = !isGenerating,
                modifier = Modifier.weight(1f),
                onClick = onExtend,
            ) {
                ExtendFastIcon(color = StudioColors.Secondary, size = 20.dp)
            }

            StudioActionButton(
                text = "LƯU MIDI",
                backgroundBrush = Brush.horizontalGradient(
                    listOf(StudioColors.Surface, StudioColors.Surface)
                ),
                borderColor = if (hasTrack) StudioColors.Border else StudioColors.Divider,
                textColor = if (hasTrack) StudioColors.TextPrimary else StudioColors.TextMuted,
                enabled = !isGenerating && hasTrack,
                modifier = Modifier.weight(1f),
                onClick = onSave,
            ) {
                SaveMidiIcon(
                    color = if (hasTrack) StudioColors.Success else StudioColors.TextMuted,
                    size = 20.dp,
                )
            }
        }

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            StudioActionButton(
                text = "SINH AI",
                backgroundBrush = Brush.horizontalGradient(
                    listOf(StudioColors.Primary, StudioColors.PrimaryEnd)
                ),
                borderColor = StudioColors.Primary.copy(alpha = 0.7f),
                textColor = StudioColors.TextPrimary,
                enabled = !isGenerating,
                modifier = Modifier.weight(1f),
                onClick = onGenerateAi,
            ) {
                SparkleGenIcon(color = StudioColors.TextPrimary, size = 20.dp)
            }

            StudioActionButton(
                text = "XUẤT WAV",
                backgroundBrush = Brush.horizontalGradient(
                    listOf(StudioColors.Surface, StudioColors.Surface)
                ),
                borderColor = if (hasTrack) StudioColors.Secondary else StudioColors.Divider,
                textColor = if (hasTrack) StudioColors.TextPrimary else StudioColors.TextMuted,
                enabled = !isGenerating && hasTrack,
                modifier = Modifier.weight(1f),
                onClick = onExportWav,
            ) {
                SaveMidiIcon(
                    color = if (hasTrack) StudioColors.Secondary else StudioColors.TextMuted,
                    size = 20.dp,
                )
            }
        }
    }
}

@Composable
private fun StudioActionButton(
    text: String,
    backgroundBrush: Brush,
    borderColor: Color,
    textColor: Color,
    enabled: Boolean,
    modifier: Modifier = Modifier,
    onClick: () -> Unit,
    icon: @Composable () -> Unit,
) {
    val interactionSource = remember { MutableInteractionSource() }
    val pressed by interactionSource.collectIsPressedAsState()
    val scale by animateFloatAsState(if (pressed && enabled) 0.96f else 1f, label = "btnScale")
    val shape = RoundedCornerShape(20.dp)

    Box(
        modifier = modifier
            .height(56.dp)
            .scale(scale)
            .alpha(if (enabled || text == "Đang tạo...") 1f else 0.55f)
            .clip(shape)
            .background(backgroundBrush)
            .border(width = 1.dp, color = borderColor, shape = shape)
            .clickable(
                interactionSource = interactionSource,
                indication = null,
                enabled = enabled,
                onClick = onClick,
            ),
        contentAlignment = Alignment.Center,
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            icon()
            Spacer(Modifier.width(8.dp))
            Text(
                text = text,
                color = textColor,
                fontSize = 13.sp,
                fontWeight = FontWeight.SemiBold,
                letterSpacing = 0.5.sp,
            )
        }
    }
}
