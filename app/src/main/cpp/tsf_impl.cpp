#include <jni.h>
#include <cstdint>
#include <string>
#include <vector>

#if __has_include("tsf.h")
#define TSF_IMPLEMENTATION
#include "tsf.h"
#define HAS_TSF 1
#else
#define HAS_TSF 0
#endif

#if HAS_TSF && __has_include("tml.h")
#define TML_IMPLEMENTATION
#include "tml.h"
#define HAS_TML 1
#else
#define HAS_TML 0
#endif

/**
 * Cầu nối JNI cho MidiPlayer.renderMidiToPcm().
 * Sửa lỗi mất âm thanh sớm:
 *  - Xử lý NOTE_ON với velocity == 0 như NOTE_OFF đúng chuẩn MIDI.
 *  - Giới hạn max_voices hợp lý để không bị cướp tiếng khi nhiều track đánh cùng lúc.
 *  - Render thêm phần release tail (~1.5s) sau nốt cuối để âm thanh tắt mượt tự nhiên.
 *  - Hỗ trợ bài dài tới 180s.
 */
extern "C" JNIEXPORT jshortArray JNICALL
Java_com_microai_musicstudio_MidiPlayer_renderMidiToPcm(
        JNIEnv* env,
        jobject /* thiz */,
        jstring midiPath,
        jstring sf2Path,
        jint sampleRate) {
#if HAS_TSF && HAS_TML
    const char* midiFile = env->GetStringUTFChars(midiPath, nullptr);
    const char* sf2File  = env->GetStringUTFChars(sf2Path, nullptr);

    tsf* g_tsf = tsf_load_filename(sf2File);
    tml_message* g_midi = tml_load_filename(midiFile);

    env->ReleaseStringUTFChars(midiPath, midiFile);
    env->ReleaseStringUTFChars(sf2Path, sf2File);

    if (!g_tsf || !g_midi) {
        if (g_midi) tml_free(g_midi);
        if (g_tsf) tsf_close(g_tsf);
        return env->NewShortArray(0);
    }

    tsf_set_output(g_tsf, TSF_MONO, sampleRate, -4.0f);
    tsf_set_max_voices(g_tsf, 64);

    const int blockSize = 64;
    const int maxSamples = sampleRate * 180; // tối đa 180s
    const int tailSamples = static_cast<int>(sampleRate * 1.5); // 1.5s ngân mượt cuối bài
    std::vector<short> pcm;
    pcm.reserve(sampleRate * 10);

    double msec = 0.0;
    const double blockMs = (1000.0 * blockSize) / static_cast<double>(sampleRate);
    tml_message* msg = g_midi;
    std::vector<short> chunk(blockSize);

    // 1. Render toàn bộ sự kiện MIDI
    while (msg && static_cast<int>(pcm.size()) < maxSamples) {
        msec += blockMs;
        while (msg && msg->time <= msec) {
            switch (msg->type) {
                case TML_PROGRAM_CHANGE:
                    tsf_channel_set_presetnumber(
                        g_tsf, msg->channel, msg->program, (msg->channel == 9)
                    );
                    break;
                case TML_NOTE_ON:
                    if (msg->velocity == 0) {
                        tsf_channel_note_off(g_tsf, msg->channel, msg->key);
                    } else {
                        tsf_channel_note_on(
                            g_tsf, msg->channel, msg->key, msg->velocity / 127.0f
                        );
                    }
                    break;
                case TML_NOTE_OFF:
                    tsf_channel_note_off(g_tsf, msg->channel, msg->key);
                    break;
                case TML_PITCH_BEND:
                    tsf_channel_set_pitchwheel(g_tsf, msg->channel, msg->pitch_bend);
                    break;
                case TML_CONTROL_CHANGE:
                    tsf_channel_midi_control(
                        g_tsf, msg->channel, msg->control, msg->control_value
                    );
                    break;
            }
            msg = msg->next;
        }
        tsf_render_short(g_tsf, chunk.data(), blockSize, 0);
        pcm.insert(pcm.end(), chunk.begin(), chunk.end());
    }

    // 2. Render thêm đuôi release/reverb để không bị cắt cụt âm thanh cuối bài
    int renderedTail = 0;
    while (renderedTail < tailSamples && static_cast<int>(pcm.size()) < maxSamples) {
        if (tsf_active_voice_count(g_tsf) == 0 && renderedTail > sampleRate / 4) {
            break;
        }
        tsf_render_short(g_tsf, chunk.data(), blockSize, 0);
        pcm.insert(pcm.end(), chunk.begin(), chunk.end());
        renderedTail += blockSize;
    }

    tml_free(g_midi);
    tsf_close(g_tsf);

    jshortArray result = env->NewShortArray(static_cast<jsize>(pcm.size()));
    env->SetShortArrayRegion(result, 0, static_cast<jsize>(pcm.size()), pcm.data());
    return result;
#else
    (void)midiPath;
    (void)sf2Path;
    (void)sampleRate;
    return env->NewShortArray(0);
#endif
}
