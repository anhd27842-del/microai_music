package com.microai.musicstudio

import android.content.Context
import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioTrack
import java.io.File

/**
 * MidiPlayer - Cầu nối Kotlin <-> JNI TinySoundFont + AudioTrack offline.
 * Yêu cầu đặt `tsf.h` vào app/src/main/cpp/ và `TimGM6mb.sf2` vào app/src/main/assets/.
 */
object MidiPlayer {
    private const val SAMPLE_RATE = 44100
    private var nativeLoaded = false

    init {
        nativeLoaded = try {
            System.loadLibrary("tsf_midi")
            true
        } catch (_: UnsatisfiedLinkError) {
            false
        }
    }

    @JvmStatic
    private external fun nativeRenderMidiToPcm(
        midiPath: String,
        sf2Path: String,
        sampleRate: Int,
    ): ShortArray?

    fun renderMidiToPcm(midiPath: String, sf2Path: String): ShortArray? {
        if (!nativeLoaded) return null
        if (!File(midiPath).exists() || !File(sf2Path).exists()) return null
        return nativeRenderMidiToPcm(midiPath, sf2Path, SAMPLE_RATE)
    }

    fun play(midiPath: String, sf2Path: String, onPcmReady: ((ShortArray) -> Unit)? = null): Boolean {
        val pcm = renderMidiToPcm(midiPath, sf2Path) ?: return false
        onPcmReady?.invoke(pcm)
        if (pcm.isEmpty()) return false

        val minBuf = AudioTrack.getMinBufferSize(
            SAMPLE_RATE,
            AudioFormat.CHANNEL_OUT_MONO,
            AudioFormat.ENCODING_PCM_16BIT,
        )
        val track = AudioTrack.Builder()
            .setAudioAttributes(
                AudioAttributes.Builder()
                    .setUsage(AudioAttributes.USAGE_MEDIA)
                    .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC)
                    .build()
            )
            .setAudioFormat(
                AudioFormat.Builder()
                    .setSampleRate(SAMPLE_RATE)
                    .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                    .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
                    .build()
            )
            .setBufferSizeInBytes(maxOf(minBuf, pcm.size * 2))
            .setTransferMode(AudioTrack.MODE_STATIC)
            .build()

        track.write(pcm, 0, pcm.size)
        track.play()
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
