package com.microai.musicstudio

import android.content.Context
import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioTrack
import java.io.File
import java.util.concurrent.atomic.AtomicBoolean
import kotlin.concurrent.thread

/**
 * MidiPlayer - Cầu nối Kotlin <-> JNI TinySoundFont (`musicrenderer`) + AudioTrack.
 *
 * Đã khắc phục lỗi "nghe được 1 tí đã mất âm thanh":
 *  - Giữ tham chiếu mạnh `activeTrack` ở cấp object để Garbage Collector KHÔNG thu hồi AudioTrack giữa chừng.
 *  - Dùng `MODE_STREAM` trên luồng nền riêng (an toàn với mọi dung lượng PCM & mọi thiết bị Android).
 *  - Dừng/giải phóng sạch track cũ trước khi phát track mới.
 *  - Cung cấp callback `onProgress(0f..1f)` và `onComplete()` theo đúng số mẫu thực tế đã phát.
 */
object MidiPlayer {
    private var nativeLoaded = false
    private val lock = Any()
    private var activeTrack: AudioTrack? = null
    private val stopFlag = AtomicBoolean(false)
    @Volatile private var playbackDurationMs: Long = 0L

    init {
        nativeLoaded = try {
            System.loadLibrary("musicrenderer")
            true
        } catch (_: UnsatisfiedLinkError) {
            false
        }
    }

    external fun renderMidiToPcm(midiPath: String, sf2Path: String, sampleRate: Int): ShortArray

    fun lastPlaybackDurationMs(): Long = playbackDurationMs

    fun stop() {
        stopFlag.set(true)
        synchronized(lock) {
            try {
                activeTrack?.pause()
                activeTrack?.flush()
                activeTrack?.stop()
                activeTrack?.release()
            } catch (_: Exception) {
            } finally {
                activeTrack = null
            }
        }
    }

    fun play(
        midiPath: String,
        sf2Path: String,
        sampleRate: Int = 22050,
        onPcmReady: ((ShortArray) -> Unit)? = null,
        onProgress: ((Float) -> Unit)? = null,
        onComplete: (() -> Unit)? = null,
    ): Boolean {
        if (!nativeLoaded) return false
        if (!File(midiPath).exists() || !File(sf2Path).exists()) return false

        stop()

        val pcm = renderMidiToPcm(midiPath, sf2Path, sampleRate)
        onPcmReady?.invoke(pcm)
        if (pcm.isEmpty()) return false

        playbackDurationMs = (pcm.size.toLong() * 1000L) / sampleRate.toLong()

        val minBuf = AudioTrack.getMinBufferSize(
            sampleRate,
            AudioFormat.CHANNEL_OUT_MONO,
            AudioFormat.ENCODING_PCM_16BIT,
        ).coerceAtLeast(4096)

        val streamBufSize = maxOf(minBuf * 2, sampleRate) // ~0.5s buffer mượt, không underrun

        val track = AudioTrack.Builder()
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

        synchronized(lock) {
            activeTrack = track
            stopFlag.set(false)
        }

        thread(name = "MidiAudioPlayback", isDaemon = true) {
            try {
                track.play()
                val chunkSize = 2048
                var offset = 0
                val total = pcm.size

                while (offset < total && !stopFlag.get()) {
                    val count = minOf(chunkSize, total - offset)
                    val written = track.write(pcm, offset, count, AudioTrack.WRITE_BLOCKING)
                    if (written <= 0) break
                    offset += written
                    onProgress?.invoke((offset.toFloat() / total.toFloat()).coerceIn(0f, 1f))
                }

                // Chờ phần buffer cuối phát hết hoàn toàn trước khi release
                if (!stopFlag.get()) {
                    val tailWaitMs = ((streamBufSize / 2L) * 1000L / sampleRate.toLong()).coerceIn(120L, 650L)
                    Thread.sleep(tailWaitMs)
                }
            } catch (_: Exception) {
            } finally {
                synchronized(lock) {
                    if (activeTrack === track) {
                        try {
                            track.stop()
                            track.release()
                        } catch (_: Exception) {
                        }
                        activeTrack = null
                    }
                }
                if (!stopFlag.get()) {
                    onProgress?.invoke(1f)
                    onComplete?.invoke()
                }
            }
        }

        return true
    }

    fun sf2Path(context: Context): String {
        val f = File(context.filesDir, "TimGM6mb.sf2")
        if (!f.exists()) {
            try {
                context.assets.open("TimGM6mb.sf2").use { input ->
                    f.outputStream().use { output -> input.copyTo(output) }
                }
            } catch (_: Exception) {
                // Chưa có TimGM6mb.sf2 trong assets/
            }
        }
        return f.absolutePath
    }
}
