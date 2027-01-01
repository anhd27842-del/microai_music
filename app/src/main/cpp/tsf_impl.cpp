#include <jni.h>
#include <string>
#include <vector>

#if __has_include("tsf.h")
#define TSF_IMPLEMENTATION
#include "tsf.h"
#define HAS_TSF 1
#else
#define HAS_TSF 0
#endif

/**
 * Cầu nối JNI cho MidiPlayer.nativeRenderMidiToPcm().
 * Khi đã tải tsf.h (TinySoundFont MIT) vào thư mục cpp/,
 * có thể bổ sung parser MIDI -> tsf_note_on/off -> tsf_render_short tại đây.
 */
extern "C" JNIEXPORT jshortArray JNICALL
Java_com_microai_musicstudio_MidiPlayer_nativeRenderMidiToPcm(
    JNIEnv* env,
    jclass /* clazz */,
    jstring /* midiPath */,
    jstring sf2Path,
    jint sampleRate) {
#if HAS_TSF
    const char* sf2 = env->GetStringUTFChars(sf2Path, nullptr);
    tsf* synth = tsf_load_filename(sf2);
    env->ReleaseStringUTFChars(sf2Path, sf2);
    if (!synth) {
        return nullptr;
    }
    tsf_set_output(synth, TSF_MONO, sampleRate, 0.0f);
    // Stub render ngắn (cần nối thêm tml.h / MIDI event parser để render đủ file .mid)
    std::vector<short> pcm(static_cast<size_t>(sampleRate / 10), 0);
    tsf_render_short(synth, pcm.data(), static_cast<int>(pcm.size()), 0);
    tsf_close(synth);

    jshortArray out = env->NewShortArray(static_cast<jsize>(pcm.size()));
    env->SetShortArrayRegion(out, 0, static_cast<jsize>(pcm.size()), pcm.data());
    return out;
#else
    // Chưa có tsf.h -> trả về mảng rỗng an toàn để không crash JNI
    (void)sf2Path;
    (void)sampleRate;
    return env->NewShortArray(0);
#endif
}
