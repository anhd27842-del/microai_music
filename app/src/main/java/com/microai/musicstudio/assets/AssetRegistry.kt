package com.microai.musicstudio.assets

import android.content.Context
import android.os.Environment
import androidx.documentfile.provider.DocumentFile
import com.microai.musicstudio.os.StorageAccess
import java.io.File

/**
 * Quản lý thư mục tài nguyên công khai trên bộ nhớ máy:
 *   /storage/emulated/0/music_model/
 *     ├── models/      (.onnx, .ptl)
 *     └── soundfonts/  (.sf2, .sf3)
 *
 * Không dùng Android/data/ hay filesDir để tránh bị Android chặn và để người dùng
 * copy/paste file trực tiếp bằng trình quản lý file.
 *
 * Quyền:
 *  - Android 11+: MANAGE_EXTERNAL_STORAGE ("All files access").
 *  - Android 6–10: WRITE_EXTERNAL_STORAGE (runtime permission).
 */
object AssetRegistry {

    const val ROOT_DIR_NAME = "music_model"
    private const val MODELS_SUBDIR = "models"
    private const val SOUNDFONTS_SUBDIR = "soundfonts"
    private const val MIN_VALID_SIZE = 1024L

    // Preset model hợp lệ đã đối chiếu metadata HuggingFace (size + sha256).
    // Có thể tải thêm model/SF2 khác bằng mục "Tải từ liên kết tùy chỉnh" trong app.
    val PRESET_MODELS = listOf(
        PresetFile(
            name = "music_int8_balanced.onnx",
            displayName = "AI Model int8 (khuyên dùng)",
            sizeBytes = 336_422_190L,
            defaultUrl = "https://huggingface.co/Mr-hehe/HeHe/resolve/main/music_int8_balanced.onnx",
        ),
    )

    // Preset soundfont hợp lệ đã đối chiếu metadata HuggingFace.
    val PRESET_SOUNDFONTS = listOf(
        PresetFile(
            name = "TimGM6mb.sf2",
            displayName = "TimGM6mb SoundFont (6 MB)",
            sizeBytes = 5_969_788L,
            defaultUrl = "https://huggingface.co/Mr-hehe/HeHe/resolve/main/TimGM6mb.sf2",
        ),
    )

    /** Thư mục gốc music_model/ trên bộ nhớ công khai. */
    fun rootDir(context: Context): File {
        val root = File(Environment.getExternalStorageDirectory(), ROOT_DIR_NAME)
        ensureDir(root, context)
        return root
    }

    /** Thư mục models/. */
    fun modelsDir(context: Context): File {
        val d = File(rootDir(context), MODELS_SUBDIR)
        ensureDir(d, context)
        return d
    }

    /** Thư mục soundfonts/. */
    fun soundfontsDir(context: Context): File {
        val d = File(rootDir(context), SOUNDFONTS_SUBDIR)
        ensureDir(d, context)
        return d
    }

    private fun ensureDir(dir: File, context: Context) {
        if (!StorageAccess.hasStoragePermission(context)) return
        try {
            if (!dir.exists()) dir.mkdirs()
        } catch (_: Exception) {
        }
    }

    /** Kiểm tra đã có quyền ghi bộ nhớ công khai chưa. */
    fun hasStorageAccess(context: Context): Boolean = StorageAccess.hasStoragePermission(context)

    /**
     * Chép các asset nhúng trong APK (nếu có) ra bộ nhớ công khai.
     * CI có thể nhúng sẵn TimGM6mb.sf2 hoặc music_int8_balanced.onnx vào assets/.
     * Hàm này nên được gọi trên luồng IO vì model có thể rất lớn.
     */
    fun importBundledAssets(context: Context) {
        if (!hasStorageAccess(context)) return
        copyAssetIfMissing(context, PRESET_SOUNDFONTS.first().name, soundfontsDir(context))
        copyAssetIfMissing(context, PRESET_MODELS.first().name, modelsDir(context))
    }

    private fun copyAssetIfMissing(context: Context, assetName: String, dir: File) {
        val tmp = File(dir, assetName + ".part")
        try {
            val target = File(dir, assetName)
            val expectedSize = PRESET_MODELS.firstOrNull { it.name == assetName }?.sizeBytes
                ?: PRESET_SOUNDFONTS.firstOrNull { it.name == assetName }?.sizeBytes
                ?: -1L
            if (target.isFile && target.length() > MIN_VALID_SIZE &&
                (expectedSize <= 0L || target.length() == expectedSize)
            ) return
            val assets = try {
                context.assets.list("") ?: emptyArray()
            } catch (_: Exception) {
                emptyArray()
            }
            if (!assets.contains(assetName)) return
            context.assets.open(assetName).use { input ->
                tmp.outputStream().use { output -> input.copyTo(output, 64 * 1024) }
            }
            if (tmp.length() > MIN_VALID_SIZE &&
                (expectedSize <= 0L || tmp.length() == expectedSize)
            ) {
                if (target.exists()) target.delete()
                if (!tmp.renameTo(target)) {
                    tmp.copyTo(target, overwrite = true)
                    tmp.delete()
                }
            } else {
                tmp.delete()
            }
        } catch (_: Exception) {
            try {
                if (tmp.exists()) tmp.delete()
            } catch (_: Exception) {
            }
        }
    }

    /** Đường dẫn model mặc định (preset đầu tiên). */
    fun defaultModelPath(context: Context): String {
        return File(modelsDir(context), PRESET_MODELS.first().name).absolutePath
    }

    /** Đường dẫn SF2 mặc định. */
    fun defaultSf2Path(context: Context): String {
        return File(soundfontsDir(context), PRESET_SOUNDFONTS.first().name).absolutePath
    }

    /** File có kích thước hợp lệ; preset còn phải khớp đúng kích thước đã ghim. */
    private fun isValidAssetFile(file: File, expectedSize: Long = -1L): Boolean {
        return file.isFile && file.length() > MIN_VALID_SIZE &&
            (expectedSize <= 0L || file.length() == expectedSize)
    }

    /** Kiểm tra file model có hợp lệ không (preset phải đúng kích thước). */
    fun isValidModelFile(file: File): Boolean {
        val expected = PRESET_MODELS.firstOrNull { it.name == file.name }?.sizeBytes ?: -1L
        return isValidAssetFile(file, expected)
    }

    /** Kiểm tra file SoundFont có hợp lệ không (preset phải đúng kích thước). */
    fun isValidSoundfontFile(file: File): Boolean {
        val expected = PRESET_SOUNDFONTS.firstOrNull { it.name == file.name }?.sizeBytes ?: -1L
        return isValidAssetFile(file, expected)
    }

    /** Kiểm tra file model preset đã có chưa (đúng kích thước). */
    fun isModelInstalled(context: Context, name: String = PRESET_MODELS.first().name): Boolean {
        return isValidModelFile(File(modelsDir(context), name))
    }

    /** Kiểm tra file soundfont preset đã có chưa (đúng kích thước). */
    fun isSf2Installed(context: Context, name: String = PRESET_SOUNDFONTS.first().name): Boolean {
        return isValidSoundfontFile(File(soundfontsDir(context), name))
    }

    /** Liệt kê file model đã có trong thư mục models/. */
    fun listInstalledModels(context: Context): List<File> {
        val dir = modelsDir(context)
        return dir.listFiles()
            ?.filter { it.isFile && isValidModelFile(it) && (it.name.endsWith(".onnx", ignoreCase = true) || it.name.endsWith(".ptl", ignoreCase = true)) }
            ?.sortedBy { it.name }
            ?: emptyList()
    }

    /** Liệt kê file soundfont đã có trong thư mục soundfonts/. */
    fun listInstalledSoundfonts(context: Context): List<File> {
        val dir = soundfontsDir(context)
        return dir.listFiles()
            ?.filter { it.isFile && isValidSoundfontFile(it) && (it.name.endsWith(".sf2", ignoreCase = true) || it.name.endsWith(".sf3", ignoreCase = true)) }
            ?.sortedBy { it.name }
            ?: emptyList()
    }

    /** Xoá một file đã tải (dùng trong sheet quản lý). */
    fun deleteFile(file: File): Boolean {
        return try {
            file.delete()
        } catch (_: Exception) {
            false
        }
    }

    /** Mở/trở về thư mục gốc music_model/ qua SAF DocumentFile (để user copy/paste thủ công). */
    fun asDocumentFile(context: Context): DocumentFile? {
        val root = rootDir(context)
        return DocumentFile.fromFile(root)
    }

    data class PresetFile(
        val name: String,
        val displayName: String,
        val sizeBytes: Long,
        val defaultUrl: String,
    )
}
