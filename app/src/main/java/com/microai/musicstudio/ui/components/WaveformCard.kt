package com.microai.musicstudio.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import com.microai.musicstudio.WaveformView
import com.microai.musicstudio.ui.StudioColors

/**
 * Slim 48dp Waveform card with gradient background (#0D0D10 -> #15151C),
 * dual-layer cyan + purple glow waveform, center hairline, and playhead.
 */
@Composable
fun WaveformCard(
    pcm: ShortArray?,
    playProgress: Float,
    isPlaying: Boolean,
    modifier: Modifier = Modifier,
) {
    val shape = RoundedCornerShape(12.dp)
    Box(
        modifier = modifier
            .fillMaxWidth()
            .height(48.dp)
            .clip(shape)
            .background(StudioColors.WaveformBgGradient)
            .border(1.dp, StudioColors.Border.copy(alpha = 0.65f), shape)
            .padding(horizontal = 6.dp, vertical = 4.dp),
        contentAlignment = Alignment.Center,
    ) {
        AndroidView(
            factory = { ctx -> WaveformView(ctx) },
            update = { view ->
                view.setPcm(pcm)
                view.setPlayhead(if (isPlaying) playProgress else -1f)
            },
            modifier = Modifier.fillMaxSize(),
        )
        if (pcm == null || pcm.isEmpty()) {
            Text(
                text = "WAVEFORM",
                color = StudioColors.TextMuted.copy(alpha = 0.6f),
                fontSize = 9.sp,
                letterSpacing = 1.6.sp,
            )
        }
    }
}
