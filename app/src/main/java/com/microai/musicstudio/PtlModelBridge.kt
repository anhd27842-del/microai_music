package com.microai.musicstudio

import android.content.Context
import java.io.File
import kotlin.math.exp
import kotlin.random.Random

/**
 * Bridge for PyTorch Mobile Lite (.ptl) models (e.g., music_lite_int8.ptl).
 *
 * Uses reflection against `org.pytorch.LiteModuleLoader` so the project remains
 * resilient even if the `.ptl` asset is missing or running in a constrained environment.
 * Provides temperature + top-k + repetition-penalty sampling to eliminate repetitive loops.
 */
object PtlModelBridge {
    private const val ASSET_NAME = "music_lite_int8.ptl"
    private var moduleInstance: Any? = null
    private var loadAttempted = false
    private var cachedPath: String? = null

    fun modelFile(context: Context): File = File(context.filesDir, ASSET_NAME)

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
            cachedPath = target.absolutePath
            return target
        }
        return try {
            context.assets.open(ASSET_NAME).use { input ->
                target.outputStream().use { output -> input.copyTo(output) }
            }
            cachedPath = target.absolutePath
            target
        } catch (_: Exception) {
            null
        }
    }

    @Synchronized
    fun ensureLoaded(context: Context): Boolean {
        if (moduleInstance != null) return true
        if (loadAttempted) return false
        loadAttempted = true
        val file = copyAssetIfNeeded(context) ?: return false
        return try {
            val loaderClass = Class.forName("org.pytorch.LiteModuleLoader")
            val loadMethod = loaderClass.getMethod("load", String::class.java)
            moduleInstance = loadMethod.invoke(null, file.absolutePath)
            moduleInstance != null
        } catch (_: Throwable) {
            moduleInstance = null
            false
        }
    }

    fun statusLabel(context: Context): String = when {
        moduleInstance != null -> "AI.ptl Loaded"
        isModelAssetAvailable(context) -> "AI.ptl Ready"
        else -> "Pure Python Engine"
    }

    /**
     * Generates a diverse sequence of token IDs (or pitch/seed hints) using the `.ptl` model
     * with temperature scaling, top-k filtering, and repetition penalty.
     * Returns an empty list if `.ptl` is unavailable, allowing seamless fallback to Python.
     */
    fun sampleTokens(
        context: Context,
        promptTokens: LongArray,
        maxNewTokens: Int = 32,
        temperature: Float = 0.92f,
        topK: Int = 40,
        repPenalty: Float = 1.18f,
        seed: Long = System.nanoTime(),
    ): List<Int> {
        if (!ensureLoaded(context)) return emptyList()
        val module = moduleInstance ?: return emptyList()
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

            repeat(maxNewTokens.coerceIn(4, 128)) {
                val win = tokens.takeLast(64).toLongArray()
                val shape = longArrayOf(1L, win.size.toLong())
                val inputTensor = fromLongArray.invoke(null, win, shape)
                val inputValue = iValueFrom.invoke(null, inputTensor)
                val outIValue = forwardMethod.invoke(module, arrayOf(inputValue))

                val toTensor = outIValue?.javaClass?.getMethod("toTensor")
                val outTensor = toTensor?.invoke(outIValue)
                val dataMethod = outTensor?.javaClass?.getMethod("getDataAsFloatArray")
                val logitsAll = dataMethod?.invoke(outTensor) as? FloatArray ?: return@repeat
                if (logitsAll.isEmpty()) return@repeat

                // Take the last step's logits slice
                val vocabGuess = if (win.isNotEmpty() && logitsAll.size % win.size == 0) {
                    logitsAll.size / win.size
                } else {
                    logitsAll.size
                }
                val start = (logitsAll.size - vocabGuess).coerceAtLeast(0)
                val lastLogits = FloatArray(vocabGuess) { i -> logitsAll[start + i] }

                // Apply repetition penalty for recent tokens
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
            generated
        } catch (_: Throwable) {
            emptyList()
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
