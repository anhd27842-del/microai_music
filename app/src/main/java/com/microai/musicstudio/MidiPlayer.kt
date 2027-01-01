package com.microai.musicstudio

import android.content.Context
import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioTrack
import java.io.File

/**
 * MidiPlayer - Cầu nối Kotlin <-> JNI TinySoundFont (`musicrenderer`) + AudioTrack offline.
 */
object MidiPlayer {
    private var nativeLoaded = false

    init {
        nativeLoaded = try {
            System.loadLibrary("musicrenderer")
            true
        } catch (_: UnsatisfiedLinkError) {
            false
        }
    }

    external fun renderMidiToPcm(midiPath: String, sf2Path: String, sampleRate: Int): ShortArray

    fun play(
        midiPath: String,
        sf2Path: String,
        sampleRate: Int = 22050,
        onPcmReady: ((ShortArray) -> Unit)? = null,
    ): Boolean {
        if (!nativeLoaded) return false
        if (!File(midiPath).exists() || !File(sf2Path).exists()) return false
        val pcm = renderMidiToPcm(midiPath, sf2Path, sampleRate)
        onPcmReady?.invoke(pcm)
        if (pcm.isEmpty()) return false

        val minBuf = AudioTrack.getMinBufferSize(
            sampleRate,
            AudioFormat.CHANNEL_OUT_MONO,
            AudioFormat.ENCODING_PCM_16BIT,
        )
        val audioTrack = AudioTrack.Builder()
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
            .setBufferSizeInBytes(maxOf(minBuf, pcm.size * 2))
            .setTransferMode(AudioTrack.MODE_STATIC)
            .build()

        audioTrack.write(pcm, 0, pcm.size)
        audioTrack.play()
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
