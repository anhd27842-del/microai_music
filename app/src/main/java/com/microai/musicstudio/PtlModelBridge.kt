package com.microai.musicstudio

import android.content.Context
import com.microai.musicstudio.assets.AssetRegistry
import com.microai.musicstudio.os.StorageAccess
import java.io.File
import kotlin.math.exp
import kotlin.random.Random

data class PtlSampleResult(
    val tokens: List<Int>,
    val error: String? = null,
)

/**
 * Cầu nối PyTorch Mobile Lite (.ptl) — ví dụ `music_lite_int8.ptl`.
 *
 * Khi người dùng chọn chế độ "AI Model (.ptl)", hệ thống BẮT BUỘC dùng model thật để sinh token.
 * Nếu thiếu file model hoặc lỗi suy luận, sẽ trả về `error` rõ ràng thay vì âm thầm chạy Python thuần.
 */
object PtlModelBridge {
    private const val ASSET_NAME = "music_lite_int8.ptl"
    private var moduleInstance: Any? = null
    private var lastError: String? = null

    // Lưu cùng thư mục công khai /storage/emulated/0/music_model/models/ (không dùng filesDir).
    fun modelFile(context: Context): File = File(AssetRegistry.modelsDir(context), ASSET_NAME)

    fun isModelAssetAvailable(context: Context): Boolean {
        val f = modelFile(context)
        if (f.exists() && f.length() > 1024L) return true
        return try {
            context.assets.list("")?.contains(ASSET_NAME) == true
        } catch (_: Exception) {
            false
        }
    }

    private fun copyAssetIfNeeded(context: Context): File? {
        val target = modelFile(context)
        if (target.exists() && target.length() > 1024L) {
            return target
        }
        if (!StorageAccess.hasStoragePermission(context)) {
            lastError = "Chưa có quyền truy cập bộ nhớ để chép $ASSET_NAME vào music_model/models/"
            return null
        }
        return try {
            val tmp = File(target.parentFile, target.name + ".part")
            context.assets.open(ASSET_NAME).use { input ->
                tmp.outputStream().use { output -> input.copyTo(output, 64 * 1024) }
            }
            if (tmp.length() > 1024L) {
                if (target.exists()) target.delete()
                if (!tmp.renameTo(target)) {
                    tmp.copyTo(target, overwrite = true)
                    tmp.delete()
                }
                target
            } else {
                tmp.delete()
                lastError = "File $ASSET_NAME trong assets không hợp lệ"
                null
            }
        } catch (e: Exception) {
            lastError = "Không thể chép $ASSET_NAME từ assets: ${e.message}"
            null
        }
    }

    @Synchronized
    fun ensureLoaded(context: Context): Boolean {
        if (moduleInstance != null) return true
        lastError = null

        val file = copyAssetIfNeeded(context)
        if (file == null) {
            lastError = lastError ?: "Không tìm thấy file $ASSET_NAME trong app/assets/"
            return false
        }
        return try {
            val loaderClass = Class.forName("org.pytorch.LiteModuleLoader")
            val loadMethod = loaderClass.getMethod("load", String::class.java)
            moduleInstance = loadMethod.invoke(null, file.absolutePath)
            if (moduleInstance == null) {
                lastError = "LiteModuleLoader trả về null khi nạp $ASSET_NAME"
                false
            } else {
                true
            }
        } catch (t: Throwable) {
            moduleInstance = null
            lastError = "Lỗi nạp PyTorch Lite ($ASSET_NAME): ${t.message ?: t.javaClass.simpleName}"
            false
        }
    }

    fun getLastError(): String? = lastError

    fun statusLabel(context: Context): String = when {
        moduleInstance != null -> "Đã nạp AI.ptl"
        isModelAssetAvailable(context) -> "Sẵn sàng AI.ptl"
        else -> "Thiếu AI.ptl"
    }

    /**
     * Bắt buộc suy luận token trực tiếp từ model `.ptl`.
     * Không tự fallback sang Python nếu lỗi — trả về `PtlSampleResult(emptyList(), error)`.
     */
    fun sampleTokensStrict(
        context: Context,
        promptTokens: LongArray,
        maxNewTokens: Int = 48,
        temperature: Float = 0.92f,
        topK: Int = 40,
        repPenalty: Float = 1.20f,
        seed: Long = System.nanoTime(),
    ): PtlSampleResult {
        if (!ensureLoaded(context)) {
            return PtlSampleResult(
                tokens = emptyList(),
                error = lastError ?: "Không thể nạp AI Model ($ASSET_NAME)",
            )
        }
        val module = moduleInstance ?: return PtlSampleResult(
            tokens = emptyList(),
            error = "AI Model chưa được khởi tạo",
        )

        return try {
            val tensorClass = Class.forName("org.pytorch.Tensor")
            val iValueClass = Class.forName("org.pytorch.IValue")
            val fromLongArray = tensorClass.getMethod(
                "fromBlob",
                LongArray::class.java,
                LongArray::class.java,
            )
            val iValueFrom = iValueClass.getMethod("from", tensorClass)
            val forwardMethod = module.javaClass.getMethod("forward", Array<Any>::class.java)

            val rng = Random(seed)
            val tokens = promptTokens.toMutableList()
            val generated = mutableListOf<Int>()

            repeat(maxNewTokens.coerceIn(8, 128)) {
                val win = tokens.takeLast(64).toLongArray()
                val shape = longArrayOf(1L, win.size.toLong())
                val inputTensor = fromLongArray.invoke(null, win, shape)
                val inputValue = iValueFrom.invoke(null, inputTensor)
                val outIValue = forwardMethod.invoke(module, arrayOf(inputValue))

                val toTensor = outIValue?.javaClass?.getMethod("toTensor")
                val outTensor = toTensor?.invoke(outIValue)
                val dataMethod = outTensor?.javaClass?.getMethod("getDataAsFloatArray")
                val logitsAll = dataMethod?.invoke(outTensor) as? FloatArray
                    ?: throw IllegalStateException("Output model không phải FloatArray")
                if (logitsAll.isEmpty()) {
                    throw IllegalStateException("Model trả về logits rỗng")
                }

                val vocabGuess = if (win.isNotEmpty() && logitsAll.size % win.size == 0) {
                    logitsAll.size / win.size
                } else {
                    logitsAll.size
                }
                val start = (logitsAll.size - vocabGuess).coerceAtLeast(0)
                val lastLogits = FloatArray(vocabGuess) { i -> logitsAll[start + i] }

                // Áp dụng repetition penalty chống lặp nốt
                for (tok in tokens.takeLast(24)) {
                    val idx = tok.toInt()
                    if (idx in lastLogits.indices) {
                        lastLogits[idx] = if (lastLogits[idx] > 0f) {
                            lastLogits[idx] / repPenalty
                        } else {
                            lastLogits[idx] * repPenalty
                        }
                    }
                }

                val nextToken = sampleTopK(lastLogits, temperature.coerceIn(0.4f, 1.5f), topK, rng)
                tokens.add(nextToken.toLong())
                generated.add(nextToken)
            }

            if (generated.isEmpty()) {
                PtlSampleResult(emptyList(), "Model AI.ptl không sinh được token nào")
            } else {
                PtlSampleResult(generated, null)
            }
        } catch (t: Throwable) {
            PtlSampleResult(
                tokens = emptyList(),
                error = "Lỗi suy luận AI.ptl: ${t.message ?: t.javaClass.simpleName}",
            )
        }
    }

    private fun sampleTopK(logits: FloatArray, temp: Float, k: Int, rng: Random): Int {
        val kk = k.coerceIn(1, logits.size)
        val indexed = logits.indices.sortedByDescending { logits[it] }.take(kk)
        val maxLogit = logits[indexed.first()] / temp
        val probs = DoubleArray(indexed.size) { i ->
            exp(((logits[indexed[i]] / temp) - maxLogit).toDouble())
        }
        val sum = probs.sum().coerceAtLeast(1e-12)
        var r = rng.nextDouble() * sum
        for (i in indexed.indices) {
            r -= probs[i]
            if (r <= 0.0) return indexed[i]
        }
        return indexed.first()
    }
}
