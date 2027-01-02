package com.microai.musicstudio.export

import android.content.ContentValues
import android.content.Context
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import androidx.core.content.FileProvider
import com.microai.musicstudio.MidiPlayer
import com.microai.musicstudio.os.StorageAccess
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.BufferedOutputStream
import java.io.File
import java.io.FileOutputStream
import java.io.OutputStream

/**
 * Xuất file MIDI đã có sang WAV (thuần Java/Android, không cần ffmpeg).
 *
 * Cơ chế: dùng MidiPlayer.renderMidiToPcm (JNI TinySoundFont) để render MIDI → PCM,
 * rồi ghi header WAV (44 byte) + dữ liệu PCM.
 *
 * Lưu vào Downloads/MicroAI Studio/:
 *  - Android 10+: qua MediaStore.Downloads (không cần quyền ghi bộ nhớ cho Downloads).
 *  - Android 6–9: ghi trực tiếp file công khai (cần WRITE_EXTERNAL_STORAGE).
 */
object AudioExporter {

    private const val SAMPLE_RATE = 22050
    private const val OUTPUT_DIR_NAME = "MicroAI Studio"

    /**
     * Render MIDI sang WAV và lưu vào Downloads/MicroAI Studio/.
     * Chạy trên Dispatchers.Default để không block Main thread.
     *
     * @return Content URI (Android 10+) hoặc đường dẫn file tuyệt đối (Android cũ),
     *         hoặc null nếu thất bại.
     */
    suspend fun exportMidiToWav(
        context: Context,
        midiPath: String?,
        sf2Path: String?,
        outName: String?,
    ): String? = withContext(Dispatchers.Default) {
        midiPath ?: return@withContext null
        sf2Path ?: return@withContext null

        val midiFile = File(midiPath)
        val sf2File = File(sf2Path)
        if (!midiFile.isFile || !sf2File.isFile) return@withContext null
        if (!MidiPlayer.isNativeLoaded()) return@withContext null

        val pcm = try {
            MidiPlayer.renderMidiToPcm(midiPath, sf2Path, SAMPLE_RATE)
        } catch (_: Throwable) {
            return@withContext null
        }
        if (pcm.isEmpty()) return@withContext null

        val fileName = outName?.takeIf { it.isNotBlank() } ?: "microai_${System.currentTimeMillis()}.wav"
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            saveToMediaStore(context, fileName, pcm)
        } else {
            saveToPublicDownloads(context, fileName, pcm)
        }
    }

    private fun saveToMediaStore(context: Context, fileName: String, pcm: ShortArray): String? {
        val resolver = context.contentResolver
        val values = ContentValues().apply {
            put(MediaStore.Downloads.DISPLAY_NAME, fileName)
            put(MediaStore.Downloads.MIME_TYPE, "audio/wav")
            put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/" + OUTPUT_DIR_NAME)
            put(MediaStore.Downloads.IS_PENDING, 1)
        }
        val uri = try {
            resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values)
        } catch (_: Exception) {
            null
        } ?: return null
        return try {
            val out = resolver.openOutputStream(uri) ?: throw IllegalStateException("Không mở được đầu ra")
            out.use { stream -> writeWav(stream, pcm, SAMPLE_RATE) }
            val done = ContentValues().apply {
                put(MediaStore.Downloads.IS_PENDING, 0)
            }
            resolver.update(uri, done, null, null)
            uri.toString()
        } catch (_: Exception) {
            try {
                resolver.delete(uri, null, null)
            } catch (_: Exception) {
            }
            null
        }
    }

    private fun saveToPublicDownloads(context: Context, fileName: String, pcm: ShortArray): String? {
        if (!StorageAccess.hasStoragePermission(context)) return null
        return try {
            val dir = File(
                Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS),
                OUTPUT_DIR_NAME,
            )
            if (!dir.exists() && !dir.mkdirs()) return null
            var file = File(dir, fileName)
            if (file.exists()) {
                val base = fileName.substringBeforeLast('.', fileName)
                val ext = fileName.substringAfterLast('.', "")
                var i = 1
                while (file.exists() && i < 1000) {
                    val name = if (ext.isNotEmpty()) "${base}_$i.$ext" else "${base}_$i"
                    file = File(dir, name)
                    i++
                }
            }
            FileOutputStream(file).use { out -> writeWav(out, pcm, SAMPLE_RATE) }
            file.absolutePath
        } catch (_: Exception) {
            null
        }
    }

    /** Ghi header WAV (44 byte, PCM 16-bit mono) + dữ liệu PCM theo buffer. */
    private fun writeWav(out: OutputStream, pcm: ShortArray, sampleRate: Int) {
        val buffered = if (out is BufferedOutputStream) out else BufferedOutputStream(out, 64 * 1024)
        val byteRate = sampleRate * 2
        val dataSize = pcm.size * 2
        val totalSize = 36 + dataSize

        buffered.write("RIFF".toByteArray(Charsets.US_ASCII))
        writeInt(buffered, totalSize)
        buffered.write("WAVE".toByteArray(Charsets.US_ASCII))

        buffered.write("fmt ".toByteArray(Charsets.US_ASCII))
        writeInt(buffered, 16)
        writeShort(buffered, 1) // PCM
        writeShort(buffered, 1) // mono
        writeInt(buffered, sampleRate)
        writeInt(buffered, byteRate)
        writeShort(buffered, 2) // blockAlign
        writeShort(buffered, 16) // bits per sample

        buffered.write("data".toByteArray(Charsets.US_ASCII))
        writeInt(buffered, dataSize)

        val chunk = ByteArray(16 * 1024)
        var idx = 0
        while (idx < pcm.size) {
            var n = 0
            while (idx < pcm.size && n <= chunk.size - 2) {
                val s = pcm[idx].toInt()
                chunk[n++] = (s and 0xFF).toByte()
                chunk[n++] = ((s shr 8) and 0xFF).toByte()
                idx++
            }
            buffered.write(chunk, 0, n)
        }
        buffered.flush()
    }

    private fun writeInt(out: OutputStream, value: Int) {
        out.write(value and 0xFF)
        out.write((value shr 8) and 0xFF)
        out.write((value shr 16) and 0xFF)
        out.write((value shr 24) and 0xFF)
    }

    private fun writeShort(out: OutputStream, value: Int) {
        out.write(value and 0xFF)
        out.write((value shr 8) and 0xFF)
    }

    /** Lấy Uri chia sẻ file WAV qua FileProvider hoặc trả lại content URI của MediaStore. */
    fun getWavUri(context: Context, wavPath: String): Uri? {
        if (wavPath.startsWith("content://")) return Uri.parse(wavPath)
        val file = File(wavPath)
        if (!file.isFile) return null
        return try {
            FileProvider.getUriForFile(
                context,
                "${context.packageName}.fileprovider",
                file,
            )
        } catch (_: Exception) {
            null
        }
    }
}
