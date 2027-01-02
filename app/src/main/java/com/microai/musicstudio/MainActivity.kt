package com.microai.musicstudio

import android.content.ContentValues
import android.content.Context
import android.graphics.Color
import android.os.Build
import android.os.Bundle
import android.os.Environment
import android.provider.MediaStore
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import com.microai.musicstudio.os.StorageAccess
import com.microai.musicstudio.ui.MicroAiStudioTheme
import com.microai.musicstudio.ui.StudioScreen
import java.io.File

class MainActivity : ComponentActivity() {
    private val vm: MusicViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge(
            statusBarStyle = SystemBarStyle.dark(Color.parseColor("#0B0B0F")),
            navigationBarStyle = SystemBarStyle.dark(Color.parseColor("#0B0B0F")),
        )
        if (!Python.isStarted()) {
            Python.start(AndroidPlatform(this))
        }
        setContent {
            MicroAiStudioTheme {
                StudioScreen(vm = vm, context = this)
            }
        }
    }
}

fun saveToDownloads(context: Context, midiPath: String?): Boolean {
    midiPath ?: return false
    val src = File(midiPath)
    if (!src.isFile) return false
    return try {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            val values = ContentValues().apply {
                put(MediaStore.Downloads.DISPLAY_NAME, src.name)
                put(MediaStore.Downloads.MIME_TYPE, "audio/midi")
                put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/MicroAI Studio")
                put(MediaStore.Downloads.IS_PENDING, 1)
            }
            val resolver = context.contentResolver
            val uri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values) ?: return false
            try {
                val out = resolver.openOutputStream(uri) ?: throw IllegalStateException("Không mở được đầu ra")
                out.use { stream ->
                    src.inputStream().use { input -> input.copyTo(stream) }
                }
                val done = ContentValues().apply {
                    put(MediaStore.Downloads.IS_PENDING, 0)
                }
                resolver.update(uri, done, null, null)
                true
            } catch (_: Exception) {
                try {
                    resolver.delete(uri, null, null)
                } catch (_: Exception) {
                }
                false
            }
        } else {
            if (!StorageAccess.hasStoragePermission(context)) return false
            val downloads = Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS)
            val dir = File(downloads, "MicroAI Studio")
            if (!dir.exists() && !dir.mkdirs()) return false
            var dst = File(dir, src.name)
            if (dst.exists()) {
                val base = src.nameWithoutExtension
                val ext = src.extension
                var i = 1
                while (dst.exists() && i < 1000) {
                    val name = if (ext.isNotEmpty()) "${base}_$i.$ext" else "${base}_$i"
                    dst = File(dir, name)
                    i++
                }
            }
            src.copyTo(dst, overwrite = false)
            true
        }
    } catch (_: Exception) {
        false
    }
}
