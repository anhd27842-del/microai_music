#define TSF_IMPLEMENTATION
#include "tsf.h"

#include <jni.h>
#include <vector>
#include <cstdint>
#include <string>

extern "C" JNIEXPORT jshortArray JNICALL
Java_com_microai_musicstudio_MidiPlayer_renderMidiToPcm(
        JNIEnv* env,
        jobject /* this */,
        jstring midiPath,
        jstring sf2Path,
        jint sampleRate) {

    const char* midiFile = env->GetStringUTFChars(midiPath, nullptr);
    const char* sf2File  = env->GetStringUTFChars(sf2Path, nullptr);

    // Load soundfont
    tsf* g_tsf = tsf_load_filename(sf2File);
    if (!g_tsf) {
        env->ReleaseStringUTFChars(midiPath, midiFile);
        env->ReleaseStringUTFChars(sf2Path, sf2File);
        return env->NewShortArray(0);
    }

    tsf_set_output(g_tsf, TSF_MONO, sampleRate, 0.0f);

    // Load MIDI
    tsf* g_midi = tsf_load_filename(midiFile);
    if (!g_midi) {
        tsf_close(g_tsf);
        env->ReleaseStringUTFChars(midiPath, midiFile);
        env->ReleaseStringUTFChars(sf2Path, sf2File);
        return env->NewShortArray(0);
    }

    // Render to buffer
    const int bufSize = sampleRate * 60;   // 60 giây tối đa
    std::vector<short> buffer(bufSize);
    tsf_render_short(g_midi, buffer.data(), bufSize, 0);

    tsf_close(g_midi);
    tsf_close(g_tsf);

    env->ReleaseStringUTFChars(midiPath, midiFile);
    env->ReleaseStringUTFChars(sf2Path, sf2File);

    // Copy ra Java short[]
    jshortArray result = env->NewShortArray(bufSize);
    env->SetShortArrayRegion(result, 0, bufSize, buffer.data());
    return result;
}
