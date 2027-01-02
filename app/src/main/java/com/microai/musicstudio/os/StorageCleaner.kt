package com.microai.musicstudio.os

import android.content.Context
import com.microai.musicstudio.assets.AssetDownloadManager
import com.microai.musicstudio.assets.AssetRegistry
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File

/** Thống kê dung lượng trước khi dọn dẹp. */
data class CleanupScan(
    val cacheBytes: Long = 0L,
    val tempDownloadBytes: Long = 0L,
    val oldGeneratedBytes: Long = 0L,
    val modelBytes: Long = 0L,
    val soundfontBytes: Long = 0L,
    val modelCount: Int = 0,
    val soundfontCount: Int = 0,
) {
    /** Cache ứng dụng + file tải dở + file sinh nhạc cũ. */
    val junkBytes: Long get() = cacheBytes + tempDownloadBytes + oldGeneratedBytes
}

/** Tuỳ chọn dọn dẹp: mặc định chỉ dọn rác, xoá model/SF2 phải bật tường minh. */
data class CleanupOptions(
    val cleanJunk: Boolean = true,
    val cleanModels: Boolean = false,
    val cleanSoundfonts: Boolean = false,
)

data class CleanupResult(
    val freedJunkBytes: Long = 0L,
    val freedAssetBytes: Long = 0L,
    val deletedModels: Int = 0,
    val deletedSoundfonts: Int = 0,
    val failedDeletes: Int = 0,
    val errorMessage: String? = null,
) {
    val totalFreedBytes: Long get() = freedJunkBytes + freedAssetBytes
}

/**
 * Dọn dữ liệu rác của ứng dụng và (tuỳ chọn) model/SF2 đã tải.
 *
 * Chỉ xoá những file chắc chắn là rác:
 *  - Nội dung cacheDir / externalCacheDir của ứng dụng.
 *  - File tạm .part/.tmp/.temp trong /storage/emulated/0/music_model/ (trừ file đang tải).
 *  - MIDI/PNG cũ trong filesDir, trừ bài hiện tại / bài trước / biểu đồ đang dùng.
 *  - File trong background_tracks/ (nhạc nền sinh tự động).
 * Không đụng tới database Room, cài đặt, hay file model/SF2 nếu người dùng không chọn.
 */
object StorageCleaner {
    private val GENERATED_MIDI_REGEX = Regex("^(output|ai_output|varied|extended)_\\d+\\.mid$")
    private val GENERATED_PNG_REGEX = Regex("^learning_curve_\\d+\\.png$")
    private val TEMP_SUFFIXES = listOf(".part", ".tmp", ".temp")

    private fun isTempFile(name: String): Boolean =
        TEMP_SUFFIXES.any { name.endsWith(it, ignoreCase = true) }

    suspend fun scan(context: Context, keepPaths: Set<String> = emptySet()): CleanupScan =
        withContext(Dispatchers.IO) {
            scanInternal(context.applicationContext, keepPaths)
        }

    suspend fun clean(
        context: Context,
        options: CleanupOptions,
        keepPaths: Set<String> = emptySet(),
    ): CleanupResult = withContext(Dispatchers.IO) {
        cleanInternal(context.applicationContext, options, keepPaths)
    }

    private fun scanInternal(context: Context, keepPaths: Set<String>): CleanupScan {
        val keep = keepPaths.map { File(it).absolutePath }.toSet()
        val manager = AssetDownloadManager.get(context)
        val activeTemp = manager.activeTempPaths()

        val root = AssetRegistry.rootDir(context)
        val modelsDir = AssetRegistry.modelsDir(context)
        val soundfontsDir = AssetRegistry.soundfontsDir(context)

        val cacheBytes = listOfNotNull(context.cacheDir, context.externalCacheDir)
            .sumOf { dirSize(it) }

        val tempFiles = mutableListOf<File>()
        collectTempFiles(root, activeTemp, tempFiles)
        val tempBytes = tempFiles.sumOf { safeLength(it) }

        val oldFiles = mutableListOf<File>()
        collectGeneratedJunk(context, keep, oldFiles)
        val oldBytes = oldFiles.sumOf { safeLength(it) }

        val modelFiles = try {
            modelsDir.listFiles()?.filter { it.isFile && !isTempFile(it.name) } ?: emptyList()
        } catch (_: Exception) {
            emptyList()
        }
        val soundfontFiles = try {
            soundfontsDir.listFiles()?.filter { it.isFile && !isTempFile(it.name) } ?: emptyList()
        } catch (_: Exception) {
            emptyList()
        }

        return CleanupScan(
            cacheBytes = cacheBytes,
            tempDownloadBytes = tempBytes,
            oldGeneratedBytes = oldBytes,
            modelBytes = modelFiles.sumOf { safeLength(it) },
            soundfontBytes = soundfontFiles.sumOf { safeLength(it) },
            modelCount = modelFiles.size,
            soundfontCount = soundfontFiles.size,
        )
    }

    private fun cleanInternal(
        context: Context,
        options: CleanupOptions,
        keepPaths: Set<String>,
    ): CleanupResult {
        val keep = keepPaths.map { File(it).absolutePath }.toSet()
        val manager = AssetDownloadManager.get(context)
        val root = AssetRegistry.rootDir(context)
        val modelsDir = AssetRegistry.modelsDir(context)
        val soundfontsDir = AssetRegistry.soundfontsDir(context)

        var freedJunk = 0L
        var freedAsset = 0L
        var deletedModels = 0
        var deletedSoundfonts = 0
        var failedDeletes = 0
        var firstError: String? = null

        fun recordFailure(file: File) {
            failedDeletes++
            if (firstError == null) firstError = "Không xoá được ${file.name}"
        }

        fun deleteOne(file: File, onDeleted: (Long) -> Unit) {
            if (!file.exists()) return
            val size = safeLength(file)
            val deleted = try {
                file.delete()
            } catch (_: Exception) {
                false
            }
            if (deleted) {
                onDeleted(size)
            } else {
                recordFailure(file)
            }
        }

        if (options.cleanModels) {
            manager.activeDestFiles()
                .filter { it.parentFile?.absolutePath == modelsDir.absolutePath }
                .forEach { manager.cancel(it) }
            val activeTemp = manager.activeTempPaths()
            val files = try {
                modelsDir.listFiles()?.filter { it.isFile } ?: emptyList()
            } catch (_: Exception) {
                emptyList()
            }
            for (file in files) {
                if (isTempFile(file.name) || file.absolutePath in activeTemp) continue
                deleteOne(file) { size ->
                    freedAsset += size
                    deletedModels++
                }
            }
        }

        if (options.cleanSoundfonts) {
            manager.activeDestFiles()
                .filter { it.parentFile?.absolutePath == soundfontsDir.absolutePath }
                .forEach { manager.cancel(it) }
            val activeTemp = manager.activeTempPaths()
            val files = try {
                soundfontsDir.listFiles()?.filter { it.isFile } ?: emptyList()
            } catch (_: Exception) {
                emptyList()
            }
            for (file in files) {
                if (isTempFile(file.name) || file.absolutePath in activeTemp) continue
                deleteOne(file) { size ->
                    freedAsset += size
                    deletedSoundfonts++
                }
            }
        }

        if (options.cleanJunk) {
            listOfNotNull(context.cacheDir, context.externalCacheDir).forEach { dir ->
                clearDirectory(dir, ::recordFailure) { size -> freedJunk += size }
            }

            val activeTemp = manager.activeTempPaths()
            val tempFiles = mutableListOf<File>()
            collectTempFiles(root, activeTemp, tempFiles)
            for (file in tempFiles) {
                deleteOne(file) { size -> freedJunk += size }
            }

            val oldFiles = mutableListOf<File>()
            collectGeneratedJunk(context, keep, oldFiles)
            for (file in oldFiles) {
                deleteOne(file) { size -> freedJunk += size }
            }
        }

        if (options.cleanModels || options.cleanSoundfonts) {
            manager.clearFinishedStates()
        }

        return CleanupResult(
            freedJunkBytes = freedJunk,
            freedAssetBytes = freedAsset,
            deletedModels = deletedModels,
            deletedSoundfonts = deletedSoundfonts,
            failedDeletes = failedDeletes,
            errorMessage = firstError,
        )
    }

    private fun collectTempFiles(dir: File, activeTemp: Set<String>, out: MutableList<File>) {
        if (!dir.isDirectory) return
        val children = try {
            dir.listFiles()
        } catch (_: Exception) {
            null
        } ?: return
        for (child in children) {
            if (child.isDirectory) {
                collectTempFiles(child, activeTemp, out)
            } else if (child.isFile && isTempFile(child.name) && child.absolutePath !in activeTemp) {
                out.add(child)
            }
        }
    }

    private fun collectGeneratedJunk(context: Context, keep: Set<String>, out: MutableList<File>) {
        val filesDir = context.filesDir
        val topFiles = try {
            filesDir.listFiles()
        } catch (_: Exception) {
            null
        } ?: return
        for (file in topFiles) {
            if (!file.isFile) continue
            val name = file.name
            val namedJunk = GENERATED_MIDI_REGEX.matches(name) ||
                GENERATED_PNG_REGEX.matches(name) ||
                isTempFile(name)
            if (namedJunk && file.absolutePath !in keep) {
                out.add(file)
            }
        }
        val backgroundDir = File(filesDir, "background_tracks")
        if (backgroundDir.isDirectory) {
            val children = try {
                backgroundDir.listFiles()
            } catch (_: Exception) {
                null
            } ?: return
            for (file in children) {
                if (file.isFile && file.absolutePath !in keep) {
                    out.add(file)
                }
            }
        }
    }

    private fun clearDirectory(
        dir: File?,
        onFailure: (File) -> Unit,
        onFreed: (Long) -> Unit,
    ) {
        if (dir == null || !dir.exists()) return
        val children = try {
            dir.listFiles()
        } catch (_: Exception) {
            null
        } ?: return
        for (child in children) {
            if (child.isDirectory) {
                clearDirectory(child, onFailure, onFreed)
                try {
                    child.delete()
                } catch (_: Exception) {
                }
            } else {
                val size = safeLength(child)
                val deleted = try {
                    child.delete()
                } catch (_: Exception) {
                    false
                }
                if (deleted) onFreed(size) else onFailure(child)
            }
        }
    }

    private fun dirSize(dir: File?): Long {
        if (dir == null || !dir.exists()) return 0L
        val children = try {
            dir.listFiles()
        } catch (_: Exception) {
            null
        } ?: return 0L
        var total = 0L
        for (child in children) {
            total += if (child.isDirectory) dirSize(child) else safeLength(child)
        }
        return total
    }

    private fun safeLength(file: File): Long = try {
        file.length()
    } catch (_: Exception) {
        0L
    }
}
