package com.microai.musicstudio

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.util.AttributeSet
import android.view.View
import kotlin.math.abs
import kotlin.math.max

/** WaveformView - Custom View vẽ waveform từ PCM int16 (siêu nhẹ, không cần WAV). */
class WaveformView @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null,
) : View(context, attrs) {
    private var peaks: FloatArray = FloatArray(0)
    private val paint = Paint().apply {
        color = Color.parseColor("#4CAF50")
        strokeWidth = 2f
        isAntiAlias = true
    }

    fun setPcm(pcm: ShortArray?) {
        if (pcm == null || pcm.isEmpty()) {
            peaks = FloatArray(0)
            invalidate()
            return
        }
        val target = 200
        val step = max(1, pcm.size / target)
        peaks = FloatArray(pcm.size / step) { i ->
            var maxAbs = 0
            for (j in i * step until minOf((i + 1) * step, pcm.size)) {
                maxAbs = maxOf(maxAbs, abs(pcm[j].toInt()))
            }
            maxAbs / 32768f
        }
        invalidate()
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        if (peaks.isEmpty()) return
        val w = width.toFloat()
        val h = height.toFloat()
        val mid = h / 2f
        val dx = w / peaks.size
        for (i in peaks.indices) {
            val x = i * dx
            val amp = peaks[i] * mid * 0.9f
            canvas.drawLine(x, mid - amp, x, mid + amp, paint)
        }
    }
}
