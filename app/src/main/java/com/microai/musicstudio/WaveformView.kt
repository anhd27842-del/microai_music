package com.microai.musicstudio

import android.content.Context
import android.graphics.BlurMaskFilter
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Shader
import android.util.AttributeSet
import android.view.View
import kotlin.math.abs
import kotlin.math.max

/**
 * Upgraded WaveformView — draws dual-layer PCM waveform:
 *  - Soft purple BlurMaskFilter glow layer
 *  - Sharp cyan->indigo core gradient layer
 *  - Center hairline (#1E1E28)
 *  - Optional playhead vertical marker
 */
class WaveformView @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null,
) : View(context, attrs) {
    private var peaks: FloatArray = FloatArray(0)
    private var playhead: Float = -1f

    private val centerLinePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#1E1E28")
        strokeWidth = 2f
    }

    private val glowPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#8B5CF6")
        alpha = 115
        strokeWidth = 6f
        strokeCap = Paint.Cap.ROUND
        maskFilter = BlurMaskFilter(8f, BlurMaskFilter.Blur.NORMAL)
    }

    private val corePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#22D3EE")
        strokeWidth = 2.6f
        strokeCap = Paint.Cap.ROUND
    }

    private val playheadGlowPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#22D3EE")
        alpha = 80
        strokeWidth = 8f
    }

    private val playheadPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#F1F5F9")
        strokeWidth = 2.2f
    }

    init {
        // Software layer ensures BlurMaskFilter renders cleanly on all devices.
        setLayerType(LAYER_TYPE_SOFTWARE, null)
    }

    override fun onSizeChanged(w: Int, h: Int, oldw: Int, oldh: Int) {
        super.onSizeChanged(w, h, oldw, oldh)
        if (w > 0) {
            corePaint.shader = LinearGradient(
                0f, 0f, w.toFloat(), 0f,
                intArrayOf(
                    Color.parseColor("#22D3EE"),
                    Color.parseColor("#8B5CF6"),
                    Color.parseColor("#6366F1"),
                ),
                null,
                Shader.TileMode.CLAMP,
            )
        }
    }

    fun setPcm(pcm: ShortArray?) {
        if (pcm == null || pcm.isEmpty()) {
            peaks = FloatArray(0)
            invalidate()
            return
        }
        val target = 160
        val step = max(1, pcm.size / target)
        val count = pcm.size / step
        peaks = FloatArray(count) { i ->
            var maxAbs = 0
            val start = i * step
            val end = minOf(start + step, pcm.size)
            for (j in start until end) {
                val a = abs(pcm[j].toInt())
                if (a > maxAbs) maxAbs = a
            }
            maxAbs / 32768f
        }
        invalidate()
    }

    fun setPlayhead(progress: Float) {
        if (progress != playhead) {
            playhead = progress
            invalidate()
        }
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        val w = width.toFloat()
        val h = height.toFloat()
        val mid = h / 2f

        // Center divider hairline
        canvas.drawLine(0f, mid, w, mid, centerLinePaint)

        if (peaks.isNotEmpty()) {
            val dx = w / peaks.size
            // Layer 1: Purple glow blur
            for (i in peaks.indices) {
                val x = i * dx + dx * 0.5f
                val amp = max(1.5f, peaks[i] * mid * 0.88f)
                canvas.drawLine(x, mid - amp, x, mid + amp, glowPaint)
            }
            // Layer 2: Crisp cyan->purple->indigo core
            for (i in peaks.indices) {
                val x = i * dx + dx * 0.5f
                val amp = max(1.5f, peaks[i] * mid * 0.86f)
                canvas.drawLine(x, mid - amp, x, mid + amp, corePaint)
            }
        }

        // Playhead marker
        if (playhead in 0f..1f) {
            val px = playhead * w
            canvas.drawLine(px, 0f, px, h, playheadGlowPaint)
            canvas.drawLine(px, 0f, px, h, playheadPaint)
        }
    }
}
