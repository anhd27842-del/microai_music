package com.microai.musicstudio

import android.content.Context
import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioTrack
import android.os.Handler
import android.os.Looper
import com.microai.musicstudio.assets.AssetRegistry
import com.microai.musicstudio.os.StorageAccess
import java.io.File
import java.util.concurrent.atomic.AtomicInteger
import kotlin.concurrent.thread

/**
 * MidiPlayer - Cầu nối Kotlin <-> JNI TinySoundFont (`musicrenderer`) + AudioTrack.
 *
 * - Giữ tham chiếu mạnh `activeTrack` ở cấp object để GC không thu hồi AudioTrack giữa chừng.
 * - Render MIDI → PCM và phát trên luồng nền (không block Main thread).
 * - Mỗi phiên phát có token riêng để tránh race giữa stop() và callback của track cũ.
 * - Callback luôn được gọi trên Main thread để cập nhật Compose state an toàn.
 */
object MidiPlayer {
    @Volatile
    private var nativeLoaded = false

    private val lock = Any()
    private var activeTrack: AudioTrack? = null
    private val playbackToken = AtomicInteger(0)

    @Volatile
    private var playbackDurationMs: Long = 0L

    private val mainHandler: Handler by lazy { Handler(Looper.getMainLooper()) }

    init {
        nativeLoaded = try {
            System.loadLibrary("musicrenderer")
            true
        } catch (_: UnsatisfiedLinkError) {
            false
        }
    }

    external fun renderMidiToPcm(midiPath: String, sf2Path: String, sampleRate: Int): ShortArray

    fun isNativeLoaded(): Boolean = nativeLoaded

    fun lastPlaybackDurationMs(): Long = playbackDurationMs

    fun stop() {
        playbackToken.incrementAndGet()
        synchronized(lock) {
            val track = activeTrack
            activeTrack = null
            if (track != null) {
                try {
                    track.pause()
                    track.flush()
                    track.stop()
                } catch (_: Exception) {
                }
                try {
                    track.release()
                } catch (_: Exception) {
                }
            }
        }
    }

    /**
     * Bắt đầu render + phát MIDI trên luồng nền.
     * Trả về true nếu phiên phát đã được nhận (lỗi chi tiết sẽ báo qua onError).
     */
    fun play(
        midiPath: String,
        sf2Path: String,
        sampleRate: Int = 22050,
        onPcmReady: ((ShortArray) -> Unit)? = null,
        onProgress: ((Float) -> Unit)? = null,
        onComplete: (() -> Unit)? = null,
        onError: ((String) -> Unit)? = null,
    ): Boolean {
        if (!nativeLoaded) {
            post { onError?.invoke("Bộ giải mã âm thanh chưa sẵn sàng") }
            return false
        }
        if (!File(midiPath).isFile) {
            post { onError?.invoke("Không tìm thấy file MIDI") }
            return false
        }
        if (!File(sf2Path).isFile || File(sf2Path).length() <= 1024L) {
            post { onError?.invoke("Không tìm thấy file SoundFont (.sf2). Hãy tải TimGM6mb.sf2 trong Trạm tài nguyên.") }
            return false
        }

        stop()
        val myToken = playbackToken.incrementAndGet()

        thread(name = "MidiAudioPlayback", isDaemon = true) {
            var track: AudioTrack? = null
            try {
                val pcm = try {
                    renderMidiToPcm(midiPath, sf2Path, sampleRate)
                } catch (t: Throwable) {
                    post { onError?.invoke("Lỗi render MIDI: ${t.message ?: t.javaClass.simpleName}") }
                    return@thread
                }
                if (pcm.isEmpty()) {
                    post { onError?.invoke("MIDI không có dữ liệu âm thanh") }
                    return@thread
                }
                if (playbackToken.get() != myToken) return@thread

                post { onPcmReady?.invoke(pcm) }
                playbackDurationMs = (pcm.size.toLong() * 1000L) / sampleRate.toLong()

                val minBuf = AudioTrack.getMinBufferSize(
                    sampleRate,
                    AudioFormat.CHANNEL_OUT_MONO,
                    AudioFormat.ENCODING_PCM_16BIT,
                ).coerceAtLeast(4096)
                val streamBufSize = maxOf(minBuf * 2, sampleRate)

                val at = AudioTrack.Builder()
                    .setAudioAttributes(
                        AudioAttributes.Builder()
                            .setUsage(AudioAttributes.USAGE_MEDIA)
                            .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC)
                            .build()
                    )
                    .setAudioFormat(
                        AudioFormat.Builder()
                            .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                            .setSampleRate(sampleRate)
                            .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
                            .build()
                    )
                    .setBufferSizeInBytes(streamBufSize)
                    .setTransferMode(AudioTrack.MODE_STREAM)
                    .build()
                track = at

                synchronized(lock) {
                    if (playbackToken.get() != myToken) {
                        try {
                            at.release()
                        } catch (_: Exception) {
                        }
                        track = null
                        return@thread
                    }
                    activeTrack = at
                }

                at.play()
                val chunkSize = 2048
                var offset = 0
                val total = pcm.size
                var lastProgressTime = 0L

                while (offset < total && playbackToken.get() == myToken) {
                    val count = minOf(chunkSize, total - offset)
                    val written = at.write(pcm, offset, count, AudioTrack.WRITE_BLOCKING)
                    if (written <= 0) break
                    offset += written
                    val now = System.currentTimeMillis()
                    if (now - lastProgressTime >= 50L || offset >= total) {
                        lastProgressTime = now
                        val p = (offset.toFloat() / total.toFloat()).coerceIn(0f, 1f)
                        post { if (playbackToken.get() == myToken) onProgress?.invoke(p) }
                    }
                }

                if (playbackToken.get() == myToken) {
                    val tailWaitMs = ((streamBufSize / 2L) * 1000L / sampleRate.toLong()).coerceIn(120L, 650L)
                    try {
                        Thread.sleep(tailWaitMs)
                    } catch (_: InterruptedException) {
                    }
                }
                val completed = playbackToken.get() == myToken
                synchronized(lock) {
                    if (activeTrack === at) activeTrack = null
                }
                try {
                    at.stop()
                } catch (_: Exception) {
                }
                try {
                    at.release()
                } catch (_: Exception) {
                }
                track = null
                if (completed) {
                    post {
                        if (playbackToken.get() == myToken) {
                            onProgress?.invoke(1f)
                            onComplete?.invoke()
                        }
                    }
                }
            } catch (t: Throwable) {
                post { onError?.invoke("Lỗi phát nhạc: ${t.message ?: t.javaClass.simpleName}") }
            } finally {
                val t = track
                if (t != null) {
                    synchronized(lock) {
                        if (activeTrack === t) activeTrack = null
                    }
                    try {
                        t.stop()
                    } catch (_: Exception) {
                    }
                    try {
                        t.release()
                    } catch (_: Exception) {
                    }
                }
            }
        }
        return true
    }

    private fun post(block: () -> Unit) {
        if (Looper.myLooper() == Looper.getMainLooper()) {
            block()
        } else {
            mainHandler.post(block)
        }
    }

    /**
     * Trả đường dẫn SoundFont công khai (/storage/emulated/0/music_model/soundfonts/).
     * Ưu tiên file người dùng chọn; nếu chưa có thì chép TimGM6mb.sf2 từ assets ra
     * sau khi đã có quyền truy cập bộ nhớ.
     */
    fun sf2Path(context: Context, preferredPath: String? = null): String {
        if (!preferredPath.isNullOrBlank()) {
            val preferred = File(preferredPath)
            if (AssetRegistry.isValidSoundfontFile(preferred)) return preferred.absolutePath
        }
        val target = File(AssetRegistry.defaultSf2Path(context))
        if (AssetRegistry.isValidSoundfontFile(target)) return target.absolutePath
        if (!StorageAccess.hasStoragePermission(context)) return target.absolutePath

        val tmp = File(target.parentFile, target.name + ".part")
        return try {
            target.parentFile?.mkdirs()
            context.assets.open("TimGM6mb.sf2").use { input ->
                tmp.outputStream().use { output -> input.copyTo(output, 64 * 1024) }
            }
            val expectedSize = AssetRegistry.PRESET_SOUNDFONTS.firstOrNull { it.name == target.name }?.sizeBytes ?: -1L
            if (tmp.length() > 1024L && (expectedSize <= 0L || tmp.length() == expectedSize)) {
                if (target.exists()) target.delete()
                if (!tmp.renameTo(target)) {
                    tmp.copyTo(target, overwrite = true)
                    tmp.delete()
                }
            } else {
                tmp.delete()
            }
            target.absolutePath
        } catch (_: Exception) {
            try {
                if (tmp.exists()) tmp.delete()
            } catch (_: Exception) {
            }
            target.absolutePath
        }
    }
}
