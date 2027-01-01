package com.microai.musicstudio.ui.components

import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.microai.musicstudio.ui.StudioColors
import kotlin.math.max
import kotlin.math.sin
import kotlin.random.Random

/**
 * Dữ liệu nốt nhẹ lấy trực tiếp từ Python/MIDI để vẽ bằng Canvas native.
 */
data class PianoNote(
    val start: Float,
    val duration: Float,
    val pitch: Int,
    val velocity: Int,
    val trackName: String,
    val isDrum: Boolean = false,
)

private data class DustParticle(
    var nx: Float,      // tọa độ chuẩn hóa 0..1 trong vùng plot
    var ny: Float,      // tọa độ chuẩn hóa 0..1 trong vùng plot
    var vx: Float,      // tốc độ trôi ngang
    var vy: Float,      // tốc độ bay lên (âm)
    var radius: Float,  // kích thước hạt
    var life: Float,    // 1f -> 0f
    var decay: Float,   // tốc độ tan
    val color: Color,
)

private fun trackColor(name: String, isDrum: Boolean): Color {
    if (isDrum) return StudioColors.TrackDrum
    return when (name.lowercase()) {
        "melody" -> StudioColors.TrackMelody
        "vocalguide" -> StudioColors.TrackVocalGuide
        "counter" -> StudioColors.TrackCounter
        "comp" -> StudioColors.TrackComp
        "bass" -> StudioColors.TrackBass
        "arp" -> StudioColors.TrackArp
        "pad" -> StudioColors.TrackPad
        else -> StudioColors.TrackMelody
    }
}

/**
 * PianoRollCanvas native thay thế WebView:
 * - Grid cao độ mờ 10%, grid nhịp mờ hơn.
 * - Màu sắc riêng theo từng track.
 * - Hiệu ứng BỤI MÀU BAY LÊN mỗi khi playhead chạy ngang qua nốt nhạc!
 */
@Composable
fun PianoRollCanvas(
    notes: List<PianoNote>,
    totalBeats: Float,
    bpm: Int,
    isGenerating: Boolean,
    isPlaying: Boolean,
    playProgress: Float, // 0f..1f
    modifier: Modifier = Modifier,
) {
    val shape = RoundedCornerShape(14.dp)
    val infinite = rememberInfiniteTransition(label = "pianoRollAnim")
    val shimmerX by infinite.animateFloat(
        initialValue = 0f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = 1600, easing = LinearEasing),
            repeatMode = RepeatMode.Restart,
        ),
        label = "shimmerX",
    )
    val idleWave by infinite.animateFloat(
        initialValue = 0f,
        targetValue = 6.28318f,
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = 3600, easing = LinearEasing),
            repeatMode = RepeatMode.Restart,
        ),
        label = "idleWave",
    )

    // Hệ thống hạt bụi màu bay lên
    val particles = remember { mutableStateListOf<DustParticle>() }
    val triggeredIndices = remember(notes) { mutableSetOf<Int>() }
    var frameTick by remember { mutableLongStateOf(0L) }

    // Reset danh sách nốt đã phát bụi khi bắt đầu phát lại từ đầu
    LaunchedEffect(isPlaying) {
        if (isPlaying) {
            triggeredIndices.clear()
        }
    }

    // Sinh hạt bụi màu khi playhead quét qua từng nốt
    LaunchedEffect(isPlaying, playProgress, notes, totalBeats) {
        if (!isPlaying || notes.isEmpty()) return@LaunchedEffect
        val beats = max(8f, totalBeats)
        val currentBeat = playProgress.coerceIn(0f, 1f) * beats
        val melodicPitches = notes.filter { !it.isDrum }.map { it.pitch }
        val pMin = (melodicPitches.minOrNull() ?: 48) - 2
        val pMax = (melodicPitches.maxOrNull() ?: 84) + 2
        val pSpan = max(12, pMax - pMin).toFloat()

        notes.forEachIndexed { idx, n ->
            if (idx !in triggeredIndices && currentBeat >= n.start && currentBeat <= n.start + max(0.3f, n.duration)) {
                triggeredIndices.add(idx)
                val baseColor = trackColor(n.trackName, n.isDrum)
                val nx = ((n.start + n.duration * 0.15f) / beats).coerceIn(0f, 1f)
                val ny = if (n.isDrum) {
                    (0.92f - ((n.pitch % 5) * 0.03f)).coerceIn(0.75f, 0.96f)
                } else {
                    (1f - ((n.pitch - pMin) / pSpan)).coerceIn(0.06f, 0.94f)
                }
                val burst = if (n.isDrum) 4 else 6
                repeat(burst) {
                    particles.add(
                        DustParticle(
                            nx = nx + (Random.nextFloat() - 0.5f) * 0.025f,
                            ny = ny + (Random.nextFloat() - 0.5f) * 0.02f,
                            vx = (Random.nextFloat() - 0.5f) * 0.06f,
                            vy = -(0.14f + Random.nextFloat() * 0.22f), // bay lên trên
                            radius = 2.0f + Random.nextFloat() * 3.8f,
                            life = 1.0f,
                            decay = 0.95f + Random.nextFloat() * 0.85f,
                            color = baseColor,
                        )
                    )
                }
            }
        }
        // Giới hạn tối đa 220 hạt để giữ 60 FPS mượt mà
        if (particles.size > 220) {
            val dropCount = particles.size - 220
            repeat(dropCount) { particles.removeAt(0) }
        }
    }

    // Vòng lặp cập nhật vật lý hạt bụi mỗi frame
    LaunchedEffect(isPlaying, particles.isNotEmpty()) {
        var lastNs = 0L
        while (isPlaying || particles.isNotEmpty()) {
            withFrameNanos { now ->
                val dt = if (lastNs == 0L) 0.016f else ((now - lastNs) / 1_000_000_000f).coerceIn(0.005f, 0.05f)
                lastNs = now
                var i = particles.size - 1
                while (i >= 0) {
                    val p = particles[i]
                    p.nx += p.vx * dt
                    p.ny += p.vy * dt
                    p.vy *= 0.985f // giảm tốc nhẹ như bụi lơ lửng
                    p.life -= p.decay * dt
                    if (p.life <= 0f || p.ny < -0.05f) {
                        particles.removeAt(i)
                    }
                    i--
                }
                frameTick = now
            }
        }
    }

    Box(
        modifier = modifier
            .fillMaxWidth()
            .clip(shape)
            .background(StudioColors.PianoRollBg)
            .border(1.dp, StudioColors.Border.copy(alpha = 0.7f), shape),
    ) {
        Canvas(modifier = Modifier.fillMaxSize()) {
            // Đọc frameTick để Canvas vẽ lại mượt mỗi frame khi có bụi
            val _tick = frameTick
            val w = size.width
            val h = size.height
            val padL = 10.dp.toPx()
            val padR = 8.dp.toPx()
            val padT = 22.dp.toPx()
            val padB = 10.dp.toPx()
            val plotW = max(10f, w - padL - padR)
            val plotH = max(10f, h - padT - padB)

            // 1. Lưới ngang cao độ (10% opacity)
            val rows = 12
            for (r in 0..rows) {
                val y = padT + (r.toFloat() / rows) * plotH
                drawLine(
                    color = Color.White.copy(alpha = if (r % 4 == 0) 0.10f else 0.05f),
                    start = Offset(padL, y),
                    end = Offset(padL + plotW, y),
                    strokeWidth = 1f,
                )
            }

            // 2. Lưới dọc nhịp
            val beats = max(8f, totalBeats)
            val barCount = max(4, (beats / 4f).toInt())
            val totalGrid = barCount * 4
            for (b in 0..totalGrid) {
                val x = padL + (b.toFloat() / totalGrid) * plotW
                val isBar = b % 4 == 0
                drawLine(
                    color = Color.White.copy(alpha = if (isBar) 0.08f else 0.03f),
                    start = Offset(x, padT),
                    end = Offset(x, padT + plotH),
                    strokeWidth = if (isBar) 1.2f else 0.7f,
                )
            }

            if (isGenerating) {
                val sweepCenter = padL + shimmerX * plotW
                drawRect(
                    brush = Brush.horizontalGradient(
                        colors = listOf(
                            Color.Transparent,
                            StudioColors.Primary.copy(alpha = 0.22f),
                            StudioColors.Secondary.copy(alpha = 0.18f),
                            Color.Transparent,
                        ),
                        startX = sweepCenter - plotW * 0.35f,
                        endX = sweepCenter + plotW * 0.35f,
                    ),
                    topLeft = Offset(padL, padT),
                    size = Size(plotW, plotH),
                )
                for (i in 0 until 14) {
                    val nx = padL + ((i * 0.072f) % 0.94f) * plotW
                    val nyFrac = 0.22f + 0.52f * ((sin(idleWave + i * 0.7f) + 1f) / 2f)
                    val ny = padT + nyFrac * (plotH - 12f)
                    val nw = (plotW / 18f) * (0.65f + 0.5f * (i % 3) * 0.3f)
                    drawRoundRect(
                        color = (if (i % 3 == 0) StudioColors.Secondary else StudioColors.Primary)
                            .copy(alpha = 0.28f),
                        topLeft = Offset(nx, ny),
                        size = Size(nw, 7f),
                        cornerRadius = CornerRadius(2.dp.toPx(), 2.dp.toPx()),
                    )
                }
            } else if (notes.isEmpty()) {
                for (i in 0 until 10) {
                    val nx = padL + (i / 10f) * plotW * 0.9f + plotW * 0.03f
                    val nyFrac = 0.28f + 0.44f * ((sin(idleWave * 0.6f + i * 0.9f) + 1f) / 2f)
                    val ny = padT + nyFrac * (plotH - 14f)
                    drawRoundRect(
                        color = StudioColors.Border.copy(alpha = 0.55f),
                        topLeft = Offset(nx, ny),
                        size = Size(plotW * 0.06f, 6f),
                        cornerRadius = CornerRadius(2.dp.toPx(), 2.dp.toPx()),
                    )
                }
            } else {
                val melodicPitches = notes.filter { !it.isDrum }.map { it.pitch }
                val pMin = (melodicPitches.minOrNull() ?: 48) - 2
                val pMax = (melodicPitches.maxOrNull() ?: 84) + 2
                val pSpan = max(12, pMax - pMin).toFloat()
                val noteRadius = CornerRadius(2.dp.toPx(), 2.dp.toPx())
                val currentBeat = if (isPlaying) playProgress * beats else -1f

                // Drums
                for (n in notes) {
                    if (!n.isDrum) continue
                    val x = padL + (n.start / beats) * plotW
                    val nw = max(3f, (n.duration / beats) * plotW)
                    val y = padT + plotH - 6.dp.toPx() - ((n.pitch % 5) * 3.dp.toPx())
                    val active = currentBeat >= n.start && currentBeat <= n.start + n.duration
                    drawRoundRect(
                        color = StudioColors.TrackDrum.copy(alpha = if (active) 1f else 0.55f),
                        topLeft = Offset(x, y),
                        size = Size(nw, 4.dp.toPx()),
                        cornerRadius = noteRadius,
                    )
                }

                // Melodic & harmonic notes
                val noteH = max(4.dp.toPx(), (plotH / pSpan) * 0.92f)
                for (n in notes) {
                    if (n.isDrum) continue
                    val x = padL + (n.start / beats) * plotW
                    val nw = max(4f, (n.duration / beats) * plotW)
                    val normP = ((n.pitch - pMin) / pSpan).coerceIn(0f, 1f)
                    val y = padT + plotH - normP * plotH - noteH
                    val baseColor = trackColor(n.trackName, false)
                    val active = currentBeat >= n.start && currentBeat <= n.start + n.duration
                    val alpha = if (active) 1.0f else (n.velocity / 127f).coerceIn(0.42f, 0.94f)

                    if (active) {
                        drawRoundRect(
                            color = baseColor.copy(alpha = 0.48f),
                            topLeft = Offset(x - 2.dp.toPx(), y - 2.dp.toPx()),
                            size = Size(nw + 4.dp.toPx(), noteH + 4.dp.toPx()),
                            cornerRadius = CornerRadius(4.dp.toPx(), 4.dp.toPx()),
                        )
                    }

                    drawRoundRect(
                        color = if (active) Color.White else baseColor.copy(alpha = alpha),
                        topLeft = Offset(x, y.coerceAtLeast(padT)),
                        size = Size(nw, noteH),
                        cornerRadius = noteRadius,
                    )
                }

                // 3. Vẽ hiệu ứng BỤI MÀU bay lên trên theo màu từng nốt
                for (p in particles) {
                    val px = padL + p.nx * plotW
                    val py = padT + p.ny * plotH
                    val alpha = p.life.coerceIn(0f, 1f)
                    val r = p.radius * (0.45f + 0.55f * alpha)
                    // Lớp quầng sáng mềm
                    drawCircle(
                        color = p.color.copy(alpha = alpha * 0.35f),
                        radius = r * 2.1f,
                        center = Offset(px, py),
                    )
                    // Lõi hạt bụi sáng
                    drawCircle(
                        color = p.color.copy(alpha = alpha * 0.95f),
                        radius = r,
                        center = Offset(px, py),
                    )
                }

                // 4. Vạch playhead đang phát
                if (isPlaying) {
                    val px = padL + playProgress.coerceIn(0f, 1f) * plotW
                    drawLine(
                        color = StudioColors.Secondary.copy(alpha = 0.30f),
                        start = Offset(px, padT),
                        end = Offset(px, padT + plotH),
                        strokeWidth = 6.dp.toPx(),
                    )
                    drawLine(
                        color = StudioColors.Secondary,
                        start = Offset(px, padT),
                        end = Offset(px, padT + plotH),
                        strokeWidth = 1.6.dp.toPx(),
                    )
                }
            }
        }

        // Nhãn góc trên + chú thích màu track tiếng Việt
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 10.dp, vertical = 5.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                text = when {
                    isGenerating -> "ĐANG SÁNG TÁC..."
                    notes.isEmpty() -> "PIANO ROLL  ·  SẴN SÀNG"
                    else -> "PIANO ROLL  ·  $bpm BPM  ·  ${notes.size} NỐT"
                },
                color = if (isGenerating) StudioColors.Secondary else StudioColors.TextMuted,
                fontSize = 9.sp,
                fontWeight = FontWeight.SemiBold,
                letterSpacing = 0.8.sp,
            )
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
                LegendDot("Giai điệu", StudioColors.TrackMelody)
                LegendDot("Bass", StudioColors.TrackBass)
                LegendDot("Trống", StudioColors.TrackDrum)
            }
        }

        if (notes.isEmpty() && !isGenerating) {
            Text(
                text = "Bấm \"SINH 8S\" để bắt đầu tạo nhạc",
                color = StudioColors.TextMuted,
                fontSize = 11.sp,
                modifier = Modifier.align(Alignment.Center),
            )
        }
    }
}

@Composable
private fun LegendDot(label: String, color: Color) {
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(3.dp)) {
        Box(
            modifier = Modifier
                .clip(RoundedCornerShape(2.dp))
                .background(color)
                .padding(3.dp)
        )
        Text(text = label, color = StudioColors.TextMuted, fontSize = 8.sp)
    }
}
