package com.microai.musicstudio.ui.components

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.sin

/**
 * Custom code-drawn vector icons using Jetpack Compose Canvas.
 * Replaces system emojis for a crisp, unified Dark Studio Pro aesthetic.
 */

@Composable
fun StudioLogoIcon(
    color: Color,
    modifier: Modifier = Modifier,
    size: Dp = 20.dp,
) {
    Canvas(modifier = modifier.size(size)) {
        val w = this.size.width
        val h = this.size.height
        val stroke = w * 0.10f
        // Equalizer bars stylized inside a subtle rounded frame
        val barHeights = listOf(0.38f, 0.78f, 0.56f, 0.88f, 0.44f)
        val gap = w / (barHeights.size * 2f)
        barHeights.forEachIndexed { idx, frac ->
            val x = gap + idx * gap * 2f
            val bh = h * frac
            val top = (h - bh) / 2f
            drawLine(
                color = color,
                start = Offset(x, top),
                end = Offset(x, top + bh),
                strokeWidth = stroke,
                cap = StrokeCap.Round,
            )
        }
    }
}

@Composable
fun MixerSlidersIcon(
    color: Color,
    modifier: Modifier = Modifier,
    size: Dp = 18.dp,
) {
    Canvas(modifier = modifier.size(size)) {
        val w = this.size.width
        val h = this.size.height
        val xs = listOf(0.22f, 0.50f, 0.78f)
        val knobs = listOf(0.32f, 0.68f, 0.42f)
        val lineW = w * 0.08f
        val knobR = w * 0.11f
        xs.forEachIndexed { i, xf ->
            val x = w * xf
            val ky = h * knobs[i]
            drawLine(color.copy(alpha = 0.5f), Offset(x, h * 0.12f), Offset(x, h * 0.88f), lineW, StrokeCap.Round)
            drawCircle(color, radius = knobR, center = Offset(x, ky))
        }
    }
}

@Composable
fun DnaHelixIcon(
    color: Color,
    modifier: Modifier = Modifier,
    size: Dp = 18.dp,
) {
    Canvas(modifier = modifier.size(size)) {
        val w = this.size.width
        val h = this.size.height
        val p1 = Path()
        val p2 = Path()
        val steps = 16
        for (i in 0..steps) {
            val t = i.toFloat() / steps
            val y = h * (0.1f + 0.8f * t)
            val dx = sin(t * PI * 2.0).toFloat() * w * 0.28f
            val x1 = w * 0.5f + dx
            val x2 = w * 0.5f - dx
            if (i == 0) {
                p1.moveTo(x1, y)
                p2.moveTo(x2, y)
            } else {
                p1.lineTo(x1, y)
                p2.lineTo(x2, y)
            }
            if (i % 4 == 2) {
                drawLine(color.copy(alpha = 0.45f), Offset(x1, y), Offset(x2, y), w * 0.06f, StrokeCap.Round)
            }
        }
        drawPath(p1, color, style = Stroke(w * 0.09f, cap = StrokeCap.Round, join = StrokeJoin.Round))
        drawPath(p2, color.copy(alpha = 0.7f), style = Stroke(w * 0.09f, cap = StrokeCap.Round, join = StrokeJoin.Round))
    }
}

@Composable
fun SparkleGenIcon(
    color: Color,
    modifier: Modifier = Modifier,
    size: Dp = 20.dp,
) {
    Canvas(modifier = modifier.size(size)) {
        val w = this.size.width
        val h = this.size.height
        val cx = w * 0.46f
        val cy = h * 0.52f
        val rOuter = w * 0.36f
        val rInner = w * 0.11f
        val path = Path().apply {
            moveTo(cx, cy - rOuter)
            quadraticTo(cx + rInner, cy - rInner, cx + rOuter, cy)
            quadraticTo(cx + rInner, cy + rInner, cx, cy + rOuter)
            quadraticTo(cx - rInner, cy + rInner, cx - rOuter, cy)
            quadraticTo(cx - rInner, cy - rInner, cx, cy - rOuter)
            close()
        }
        drawPath(path, color)
        // Small secondary star top-right
        val sx = w * 0.80f
        val sy = h * 0.24f
        val sr = w * 0.12f
        drawLine(color.copy(alpha = 0.9f), Offset(sx, sy - sr), Offset(sx, sy + sr), w * 0.06f, StrokeCap.Round)
        drawLine(color.copy(alpha = 0.9f), Offset(sx - sr, sy), Offset(sx + sr, sy), w * 0.06f, StrokeCap.Round)
    }
}

@Composable
fun VaryLoopIcon(
    color: Color,
    modifier: Modifier = Modifier,
    size: Dp = 20.dp,
) {
    Canvas(modifier = modifier.size(size)) {
        val w = this.size.width
        val h = this.size.height
        val stroke = Stroke(width = w * 0.10f, cap = StrokeCap.Round, join = StrokeJoin.Round)
        drawArc(
            color = color,
            startAngle = -140f,
            sweepAngle = 220f,
            useCenter = false,
            topLeft = Offset(w * 0.16f, h * 0.16f),
            size = Size(w * 0.68f, h * 0.68f),
            style = stroke,
        )
        // Arrowhead
        val ax = w * 0.28f
        val ay = h * 0.24f
        val arrow = Path().apply {
            moveTo(ax - w * 0.10f, ay - h * 0.06f)
            lineTo(ax + w * 0.04f, ay - h * 0.08f)
            lineTo(ax + w * 0.02f, ay + h * 0.08f)
        }
        drawPath(arrow, color, style = stroke)
    }
}

@Composable
fun ExtendFastIcon(
    color: Color,
    modifier: Modifier = Modifier,
    size: Dp = 20.dp,
) {
    Canvas(modifier = modifier.size(size)) {
        val w = this.size.width
        val h = this.size.height
        val p1 = Path().apply {
            moveTo(w * 0.18f, h * 0.24f)
            lineTo(w * 0.50f, h * 0.50f)
            lineTo(w * 0.18f, h * 0.76f)
        }
        val p2 = Path().apply {
            moveTo(w * 0.50f, h * 0.24f)
            lineTo(w * 0.82f, h * 0.50f)
            lineTo(w * 0.50f, h * 0.76f)
        }
        val st = Stroke(width = w * 0.10f, cap = StrokeCap.Round, join = StrokeJoin.Round)
        drawPath(p1, color.copy(alpha = 0.7f), style = st)
        drawPath(p2, color, style = st)
    }
}

@Composable
fun SaveMidiIcon(
    color: Color,
    modifier: Modifier = Modifier,
    size: Dp = 20.dp,
) {
    Canvas(modifier = modifier.size(size)) {
        val w = this.size.width
        val h = this.size.height
        val st = Stroke(width = w * 0.095f, cap = StrokeCap.Round, join = StrokeJoin.Round)
        // Down arrow into tray
        drawLine(color, Offset(w * 0.5f, h * 0.16f), Offset(w * 0.5f, h * 0.62f), st.width, StrokeCap.Round)
        val arrow = Path().apply {
            moveTo(w * 0.32f, h * 0.45f)
            lineTo(w * 0.50f, h * 0.64f)
            lineTo(w * 0.68f, h * 0.45f)
        }
        drawPath(arrow, color, style = st)
        val tray = Path().apply {
            moveTo(w * 0.18f, h * 0.66f)
            lineTo(w * 0.18f, h * 0.82f)
            lineTo(w * 0.82f, h * 0.82f)
            lineTo(w * 0.82f, h * 0.66f)
        }
        drawPath(tray, color, style = st)
    }
}

@Composable
fun AwardBadgeIcon(
    color: Color,
    modifier: Modifier = Modifier,
    size: Dp = 13.dp,
) {
    Canvas(modifier = modifier.size(size)) {
        val w = this.size.width
        val h = this.size.height
        val r = w * 0.30f
        drawCircle(color = color, radius = r, center = Offset(w * 0.5f, h * 0.38f), style = Stroke(w * 0.11f))
        val ribbon = Path().apply {
            moveTo(w * 0.36f, h * 0.62f)
            lineTo(w * 0.28f, h * 0.92f)
            lineTo(w * 0.50f, h * 0.78f)
            lineTo(w * 0.72f, h * 0.92f)
            lineTo(w * 0.64f, h * 0.62f)
        }
        drawPath(ribbon, color, style = Stroke(w * 0.10f, cap = StrokeCap.Round, join = StrokeJoin.Round))
    }
}

@Composable
fun MusicNoteMiniIcon(
    color: Color,
    modifier: Modifier = Modifier,
    size: Dp = 13.dp,
) {
    Canvas(modifier = modifier.size(size)) {
        val w = this.size.width
        val h = this.size.height
        drawCircle(color, radius = w * 0.16f, center = Offset(w * 0.34f, h * 0.76f))
        drawLine(color, Offset(w * 0.48f, h * 0.76f), Offset(w * 0.48f, h * 0.20f), w * 0.11f, StrokeCap.Round)
        val flag = Path().apply {
            moveTo(w * 0.48f, h * 0.20f)
            quadraticTo(w * 0.80f, h * 0.28f, w * 0.74f, h * 0.50f)
        }
        drawPath(flag, color, style = Stroke(w * 0.10f, cap = StrokeCap.Round))
    }
}

@Composable
fun ClockMiniIcon(
    color: Color,
    modifier: Modifier = Modifier,
    size: Dp = 13.dp,
) {
    Canvas(modifier = modifier.size(size)) {
        val w = this.size.width
        val h = this.size.height
        drawCircle(color, radius = w * 0.38f, center = Offset(w * 0.5f, h * 0.5f), style = Stroke(w * 0.10f))
        drawLine(color, Offset(w * 0.5f, h * 0.5f), Offset(w * 0.5f, h * 0.28f), w * 0.10f, StrokeCap.Round)
        drawLine(color, Offset(w * 0.5f, h * 0.5f), Offset(w * 0.68f, h * 0.58f), w * 0.10f, StrokeCap.Round)
    }
}

@Composable
fun PianoKeysMiniIcon(
    color: Color,
    modifier: Modifier = Modifier,
    size: Dp = 13.dp,
) {
    Canvas(modifier = modifier.size(size)) {
        val w = this.size.width
        val h = this.size.height
        drawRoundRect(
            color = color,
            topLeft = Offset(w * 0.12f, h * 0.18f),
            size = Size(w * 0.76f, h * 0.64f),
            cornerRadius = CornerRadius(w * 0.10f, w * 0.10f),
            style = Stroke(w * 0.09f),
        )
        drawLine(color, Offset(w * 0.37f, h * 0.18f), Offset(w * 0.37f, h * 0.52f), w * 0.12f, StrokeCap.Butt)
        drawLine(color, Offset(w * 0.63f, h * 0.18f), Offset(w * 0.63f, h * 0.52f), w * 0.12f, StrokeCap.Butt)
    }
}

@Composable
fun LabToolsIcon(
    color: Color,
    modifier: Modifier = Modifier,
    size: Dp = 18.dp,
) {
    Canvas(modifier = modifier.size(size)) {
        val w = this.size.width
        val h = this.size.height
        val st = Stroke(width = w * 0.09f, cap = StrokeCap.Round, join = StrokeJoin.Round)
        val count = 6
        val outer = w * 0.39f
        val inner = w * 0.25f
        val cx = w * 0.5f
        val cy = h * 0.5f
        val path = Path()
        for (i in 0 until count * 2) {
            val angle = (i * PI / count).toFloat()
            val r = if (i % 2 == 0) outer else inner
            val x = cx + cos(angle) * r
            val y = cy + sin(angle) * r
            if (i == 0) path.moveTo(x, y) else path.lineTo(x, y)
        }
        path.close()
        drawPath(path, color, style = st)
        drawCircle(color, radius = w * 0.10f, center = Offset(cx, cy), style = st)
    }
}

@Composable
fun ShareVectorIcon(
    color: Color,
    modifier: Modifier = Modifier,
    size: Dp = 18.dp,
) {
    Canvas(modifier = modifier.size(size)) {
        val w = this.size.width
        val h = this.size.height
        val p1 = Offset(w * 0.24f, h * 0.50f)
        val p2 = Offset(w * 0.74f, h * 0.24f)
        val p3 = Offset(w * 0.74f, h * 0.76f)
        drawLine(color, p1, p2, w * 0.09f, StrokeCap.Round)
        drawLine(color, p1, p3, w * 0.09f, StrokeCap.Round)
        drawCircle(color, radius = w * 0.12f, center = p1)
        drawCircle(color, radius = w * 0.12f, center = p2)
        drawCircle(color, radius = w * 0.12f, center = p3)
    }
}

@Composable
fun ChevronDownMiniIcon(
    color: Color,
    modifier: Modifier = Modifier,
    size: Dp = 12.dp,
) {
    Canvas(modifier = modifier.size(size)) {
        val w = this.size.width
        val h = this.size.height
        val p = Path().apply {
            moveTo(w * 0.20f, h * 0.36f)
            lineTo(w * 0.50f, h * 0.68f)
            lineTo(w * 0.80f, h * 0.36f)
        }
        drawPath(p, color, style = Stroke(w * 0.13f, cap = StrokeCap.Round, join = StrokeJoin.Round))
    }
}

@Composable
fun AssetBoxIcon(
    color: Color,
    modifier: Modifier = Modifier,
    size: Dp = 18.dp,
) {
    Canvas(modifier = modifier.size(size)) {
        val w = this.size.width
        val h = this.size.height
        val st = Stroke(width = w * 0.09f, cap = StrokeCap.Round, join = StrokeJoin.Round)
        val box = Path().apply {
            moveTo(w * 0.16f, h * 0.34f)
            lineTo(w * 0.50f, h * 0.14f)
            lineTo(w * 0.84f, h * 0.34f)
            lineTo(w * 0.84f, h * 0.68f)
            lineTo(w * 0.50f, h * 0.88f)
            lineTo(w * 0.16f, h * 0.68f)
            close()
        }
        drawPath(box, color, style = st)
        drawLine(color, Offset(w * 0.16f, h * 0.34f), Offset(w * 0.50f, h * 0.54f), w * 0.09f, StrokeCap.Round)
        drawLine(color, Offset(w * 0.84f, h * 0.34f), Offset(w * 0.50f, h * 0.54f), w * 0.09f, StrokeCap.Round)
        drawLine(color, Offset(w * 0.50f, h * 0.54f), Offset(w * 0.50f, h * 0.88f), w * 0.09f, StrokeCap.Round)
    }
}

@Composable
fun SettingsGearIcon(
    color: Color,
    modifier: Modifier = Modifier,
    size: Dp = 18.dp,
) {
    Canvas(modifier = modifier.size(size)) {
        val w = this.size.width
        val h = this.size.height
        val cx = w * 0.5f
        val cy = h * 0.5f
        val st = Stroke(width = w * 0.09f, cap = StrokeCap.Round)
        drawCircle(color, radius = w * 0.20f, center = Offset(cx, cy), style = st)
        for (i in 0 until 8) {
            val angle = i * PI / 4.0
            val x1 = cx + cos(angle).toFloat() * w * 0.29f
            val y1 = cy + sin(angle).toFloat() * h * 0.29f
            val x2 = cx + cos(angle).toFloat() * w * 0.43f
            val y2 = cy + sin(angle).toFloat() * h * 0.43f
            drawLine(color, Offset(x1, y1), Offset(x2, y2), w * 0.10f, StrokeCap.Round)
        }
    }
}

@Composable
fun TrashIcon(
    color: Color,
    modifier: Modifier = Modifier,
    size: Dp = 18.dp,
) {
    Canvas(modifier = modifier.size(size)) {
        val w = this.size.width
        val h = this.size.height
        val st = Stroke(width = w * 0.09f, cap = StrokeCap.Round, join = StrokeJoin.Round)
        drawLine(color, Offset(w * 0.18f, h * 0.28f), Offset(w * 0.82f, h * 0.28f), w * 0.09f, StrokeCap.Round)
        drawLine(color, Offset(w * 0.38f, h * 0.28f), Offset(w * 0.38f, h * 0.16f), w * 0.09f, StrokeCap.Round)
        drawLine(color, Offset(w * 0.62f, h * 0.28f), Offset(w * 0.62f, h * 0.16f), w * 0.09f, StrokeCap.Round)
        drawLine(color, Offset(w * 0.38f, h * 0.16f), Offset(w * 0.62f, h * 0.16f), w * 0.09f, StrokeCap.Round)
        val body = Path().apply {
            moveTo(w * 0.26f, h * 0.28f)
            lineTo(w * 0.32f, h * 0.86f)
            lineTo(w * 0.68f, h * 0.86f)
            lineTo(w * 0.74f, h * 0.28f)
        }
        drawPath(body, color, style = st)
        drawLine(color, Offset(w * 0.42f, h * 0.44f), Offset(w * 0.44f, h * 0.72f), w * 0.07f, StrokeCap.Round)
        drawLine(color, Offset(w * 0.58f, h * 0.44f), Offset(w * 0.56f, h * 0.72f), w * 0.07f, StrokeCap.Round)
    }
}

@Composable
fun OpenExternalIcon(
    color: Color,
    modifier: Modifier = Modifier,
    size: Dp = 18.dp,
) {
    Canvas(modifier = modifier.size(size)) {
        val w = this.size.width
        val h = this.size.height
        val st = Stroke(width = w * 0.09f, cap = StrokeCap.Round, join = StrokeJoin.Round)
        val box = Path().apply {
            moveTo(w * 0.46f, h * 0.20f)
            lineTo(w * 0.20f, h * 0.20f)
            lineTo(w * 0.20f, h * 0.80f)
            lineTo(w * 0.80f, h * 0.80f)
            lineTo(w * 0.80f, h * 0.54f)
        }
        drawPath(box, color, style = st)
        drawLine(color, Offset(w * 0.50f, h * 0.50f), Offset(w * 0.82f, h * 0.18f), w * 0.09f, StrokeCap.Round)
        drawLine(color, Offset(w * 0.60f, h * 0.18f), Offset(w * 0.82f, h * 0.18f), w * 0.09f, StrokeCap.Round)
        drawLine(color, Offset(w * 0.82f, h * 0.18f), Offset(w * 0.82f, h * 0.40f), w * 0.09f, StrokeCap.Round)
    }
}
