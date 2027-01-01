package com.microai.musicstudio

import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioTrack
import java.io.File

object MidiPlayer {
    init {
        System.loadLibrary("musicrenderer")
    }

    external fun renderMidiToPcm(midiPath: String, sf2Path: String, sampleRate: Int): ShortArray

    fun play(midiPath: String, sf2Path: String, sampleRate: Int = 22050) {
        val pcm = renderMidiToPcm(midiPath, sf2Path, sampleRate)
        if (pcm.isEmpty()) return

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
            .setBufferSizeInBytes(pcm.size * 2)
            .setTransferMode(AudioTrack.MODE_STATIC)
            .build()

        audioTrack.write(pcm, 0, pcm.size)
        audioTrack.play()
    }
}
