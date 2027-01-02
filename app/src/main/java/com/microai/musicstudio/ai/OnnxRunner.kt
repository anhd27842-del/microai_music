package com.microai.musicstudio.ai

import android.content.Context
import android.util.Log
import ai.onnxruntime.OnnxTensor
import ai.onnxruntime.OnnxValue
import ai.onnxruntime.OrtEnvironment
import ai.onnxruntime.OrtSession
import java.io.File
import java.nio.LongBuffer
import java.util.ArrayList
import java.util.Random

/**
 * Wrapper ONNX Runtime Android cho model music_int8_balanced.onnx.
 *
 * Chức năng:
 *  - load(context, modelFile): nạp model từ thư mục ngoài (/storage/emulated/0/music_model/models/)
 *    và cache session để không phải nạp lại 320MB mỗi lần sinh nhạc.
 *  - buildPrompt(mood, key, bpm, instrument): ánh xạ thông số sang chuỗi conditioning token.
 *  - generate(promptIds, maxNewTokens, temperature, topK): suy luận ONNX + sample token bằng Kotlin,
 *    trả về List<Int> token → MusicViewModel truyền vào generate_quick_studio(..., model_tokens=tokens).
 */
class OnnxRunner private constructor(
    private val env: OrtEnvironment,
    private val session: OrtSession,
    private val inputName: String,
    private val outputIndex: Int,
) {
    @Volatile
    private var closed = false

    companion object {
        private const val TAG = "OnnxRunner"
        private const val VOCAB_SIZE = 8256

        @Volatile
        private var cached: OnnxRunner? = null

        @Volatile
        private var cachedKey: String? = null

        /**
         * Tạo runner từ file model đã có trên máy. Trả về null nếu nạp thất bại.
         * Session được cache theo đường dẫn + kích thước + thời gian sửa đổi.
         */
        @Synchronized
        fun load(context: Context, modelFile: File): OnnxRunner? {
            if (!modelFile.isFile || modelFile.length() <= 1024L) return null
            val key = "${modelFile.absolutePath}:${modelFile.length()}:${modelFile.lastModified()}"
            cached?.let { existing ->
                if (cachedKey == key && !existing.closed) return existing
            }

            cached?.let {
                try {
                    it.closeInternal()
                } catch (_: Exception) {
                }
            }
            cached = null
            cachedKey = null

            var options: OrtSession.SessionOptions? = null
            var newSession: OrtSession? = null
            return try {
                val ortEnv = OrtEnvironment.getEnvironment()
                val opts = OrtSession.SessionOptions()
                options = opts
                // Tối ưu cho CPU mobile: ít thread, không dùng GPU để tránh crash trên thiết bị yếu.
                opts.setIntraOpNumThreads(2)
                opts.setInterOpNumThreads(2)
                val s = ortEnv.createSession(modelFile.absolutePath, opts)
                newSession = s

                val inputNames = s.inputNames
                val outputNames = s.outputNames
                if (inputNames.isEmpty() || outputNames.isEmpty()) {
                    Log.e(TAG, "Model không có input/output tensor")
                    try {
                        s.close()
                    } catch (_: Exception) {
                    }
                    return null
                }

                Log.d(TAG, "ONNX loaded input=${inputNames.first()} output=${outputNames.first()}")

                val runner = OnnxRunner(ortEnv, s, inputNames.first(), 0)
                cached = runner
                cachedKey = key
                runner
            } catch (e: Exception) {
                Log.e(TAG, "Không thể nạp ONNX model: ${e.message}", e)
                try {
                    newSession?.close()
                } catch (_: Exception) {
                }
                null
            } finally {
                try {
                    options?.close()
                } catch (_: Exception) {
                }
            }
        }

        /** Giải phóng session đang cache (dùng khi model bị thay đổi/xoá). */
        @Synchronized
        fun clearCache() {
            cached?.let {
                try {
                    it.closeInternal()
                } catch (_: Exception) {
                }
            }
            cached = null
            cachedKey = null
        }
    }

    /** Ánh xạ Mood/Key/BPM/Instrument sang chuỗi conditioning token. */
    fun buildPrompt(mood: String, key: String, bpm: Int, instrument: String): String {
        fun tag(value: String): String = value.trim().uppercase().replace(Regex("\\s+"), "_")
        return "<MOOD_${tag(mood)}> <KEY_${tag(key)}> <BPM_$bpm> <INST_${tag(instrument)}>"
    }

    /**
     * Chuyển chuỗi prompt sang danh sách ID token đơn giản (hash theo từ).
     * Lưu ý: model không kèm vocab thật nên đây là tokenizer giả, đủ ổn định để
     * tạo seed token cho generate_quick_studio.
     */
    fun tokenize(text: String): List<Int> {
        val ids = ArrayList<Int>()
        for (word in text.split(Regex("\\s+")).filter { it.isNotEmpty() }) {
            ids.add(Math.floorMod(word.hashCode(), VOCAB_SIZE))
        }
        if (ids.isEmpty()) ids.add(1)
        return ids
    }

    /**
     * Suy luận ONNX và sample token bằng top-k/temperature.
     *
     * @param promptIds    Danh sách ID token đầu vào (từ buildPrompt + tokenize).
     * @param maxNewTokens Số token mới tối đa sinh ra.
     * @param temperature  Độ ngẫu nhiên (0.1–2.0).
     * @param topK         Chỉ sample trong top-K token có logits cao nhất (0 = tắt).
     * @return Danh sách ID token mới sinh ra.
     */
    fun generate(
        promptIds: List<Int>,
        maxNewTokens: Int = 128,
        temperature: Float = 1.0f,
        topK: Int = 40,
    ): List<Int> {
        if (closed || promptIds.isEmpty()) return emptyList()
        val generated = ArrayList<Int>()
        val contextIds = ArrayList<Int>(promptIds)
        val limit = maxNewTokens.coerceIn(1, 2048)
        val rnd = Random()

        for (step in 0 until limit) {
            if (closed) break
            val logits = runInference(contextIds) ?: break
            if (logits.isEmpty()) break
            val nextId = sampleToken(logits, temperature, topK, rnd)
            if (nextId < 0) break
            generated.add(nextId)
            contextIds.add(nextId)
            // Giữ cửa sổ ngữ cảnh 64 token cuối để tránh input quá dài.
            while (contextIds.size > 64) {
                contextIds.removeAt(0)
            }
        }
        return generated
    }

    private fun runInference(tokenIds: List<Int>): FloatArray? {
        if (tokenIds.isEmpty()) return null
        var tensor: OnnxTensor? = null
        var results: OrtSession.Result? = null
        return try {
            val data = LongArray(tokenIds.size) { tokenIds[it].toLong() }
            val shape = longArrayOf(1L, tokenIds.size.toLong())
            val inputTensor = OnnxTensor.createTensor(env, LongBuffer.wrap(data), shape)
            tensor = inputTensor
            val inputs = mapOf(inputName to inputTensor)
            val res = session.run(inputs)
            results = res
            val value: OnnxValue = res.get(outputIndex)
            val outputTensor = value as? OnnxTensor ?: return null
            val raw = outputTensor.value
            extractLastLogits(raw)
        } catch (e: Exception) {
            Log.e(TAG, "Inference lỗi: ${e.message}", e)
            null
        } finally {
            try {
                results?.close()
            } catch (_: Exception) {
            }
            try {
                tensor?.close()
            } catch (_: Exception) {
            }
        }
    }

    /**
     * Lấy vector logits của vị trí token cuối cùng từ output có shape [1, seq, vocab]
     * (hoặc [seq, vocab] / [vocab]). Hàm này không giữ lại buffer của ONNX sau khi Result đóng.
     */
    private fun extractLastLogits(raw: Any?): FloatArray {
        return when (raw) {
            null -> FloatArray(0)
            is FloatArray -> raw.copyOf()
            is DoubleArray -> FloatArray(raw.size) { raw[it].toFloat() }
            is Array<*> -> {
                if (raw.isEmpty()) return FloatArray(0)
                when (val last = raw[raw.size - 1]) {
                    is FloatArray -> last.copyOf()
                    is DoubleArray -> FloatArray(last.size) { last[it].toFloat() }
                    is Array<*> -> extractLastLogits(last)
                    is Float -> floatArrayOf(last)
                    is Double -> floatArrayOf(last.toFloat())
                    else -> FloatArray(0)
                }
            }
            else -> FloatArray(0)
        }
    }

    /** Sample 1 token từ vector logits bằng top-k + temperature. */
    private fun sampleToken(
        logits: FloatArray,
        temperature: Float,
        topK: Int,
        rnd: Random,
    ): Int {
        if (logits.isEmpty()) return -1
        val t = temperature.coerceIn(0.1f, 2.0f)
        val size = logits.size
        val k = if (topK in 1 until size) topK else size
        val indexed = logits.indices
            .map { it to (logits[it] / t) }
            .sortedByDescending { it.second }
            .take(k)
        if (indexed.isEmpty()) return -1
        val maxLogit = indexed[0].second
        val probs = DoubleArray(indexed.size)
        var sum = 0.0
        for (i in indexed.indices) {
            val p = kotlin.math.exp((indexed[i].second - maxLogit).toDouble())
            probs[i] = p
            sum += p
        }
        if (sum <= 0.0 || sum.isNaN()) return indexed.first().first
        var r = rnd.nextDouble() * sum
        for (i in indexed.indices) {
            r -= probs[i]
            if (r <= 0.0) return indexed[i].first
        }
        return indexed.last().first
    }

    /**
     * Đóng session của runner này. KHÔNG đóng OrtEnvironment vì đó là singleton dùng chung.
     */
    fun close() {
        closeInternal()
        synchronized(Companion) {
            if (cached === this) {
                cached = null
                cachedKey = null
            }
        }
    }

    private fun closeInternal() {
        if (closed) return
        closed = true
        try {
            session.close()
        } catch (_: Exception) {
        }
    }
}
