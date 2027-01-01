package com.microai.musicstudio

import android.content.Context
import android.graphics.Color
import android.util.AttributeSet
import android.webkit.WebView

/** PianoRollWebView - Hiển thị file HTML/SVG piano roll do Python render_piano_roll_svg() tạo. */
class PianoRollWebView @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null,
) : WebView(context, attrs) {
    init {
        settings.javaScriptEnabled = false
        settings.allowFileAccess = true
        setBackgroundColor(Color.parseColor("#111111"))
    }

    fun loadSvgFile(htmlPath: String) {
        loadUrl("file://$htmlPath")
    }
}
