package com.microai.musicstudio.assets

import android.content.Context
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.Build
import android.os.Handler
import android.os.Looper
import androidx.compose.runtime.mutableStateMapOf
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.io.InputStream
import java.net.HttpURLConnection
import java.net.SocketTimeoutException
import java.net.URL
import java.net.UnknownHostException
import java.util.Locale
import javax.net.ssl.SSLException

/** Trạng thái của một phiên tải tài nguyên. */
enum class DownloadStatus {
    RUNNING,
    VERIFYING,
    SUCCESS,
    FAILED,
    CANCELLED,
}

/** Snapshot trạng thái tải để Compose hiển thị tiến độ / lỗi / phần trăm. */
data class DownloadState(
    val key: String,
    val fileName: String,
    val destPath: String,
    val url: String,
    val status: DownloadStatus,
    val downloadedBytes: Long = 0L,
    val totalBytes: Long = -1L,
    val error: String? = null,
    val updatedAtMs: Long = System.currentTimeMillis(),
) {
    val isActive: Boolean
        get() = status == DownloadStatus.RUNNING || status == DownloadStatus.VERIFYING

    /** 0f..1f nếu đã biết tổng kích thước, null nếu server không trả Content-Length. */
    val progress: Float?
        get() = if (totalBytes > 0L) {
            (downloadedBytes.toDouble() / totalBytes.toDouble()).coerceIn(0.0, 1.0).toFloat()
        } else {
            null
        }

    /** Phần trăm 0..100 nếu biết tổng kích thước. */
    val percent: Int?
        get() = progress?.let { (it * 100f).toInt().coerceIn(0, 100) }
}

/**
 * Trình tải tài nguyên nhẹ (không cần OkHttp, dùng HttpURLConnection có sẵn trong Android).
 *
 * - Trạng thái tải được lưu trong snapshot state map nên UI vẫn thấy tiến độ khi mở lại sheet.
 * - Hiển thị phần trăm + số byte đã tải; có thể huỷ từng phiên tải.
 * - Lưu file .part rồi rename khi xong; hỗ trợ resume bằng HTTP Range nếu server cho phép.
 * - Kiểm tra trước dung lượng trống, Content-Type, HTML giả mạo, Content-Length, kích thước dự kiến
 *   và header file SF2; mọi bất thường đều báo lỗi rõ ràng.
 */
class AssetDownloadManager private constructor(context: Context) {

    private val appContext = context.applicationContext
    private val mainHandler = Handler(Looper.getMainLooper())
    private val states = mutableStateMapOf<String, DownloadState>()
    private val lock = Any()
    private val tasks = mutableMapOf<String, DownloadTask>()

    private class DownloadTask(
        val key: String,
        val destFile: File,
        val tempFile: File,
    ) {
        @Volatile var cancelled: Boolean = false
        @Volatile var connection: HttpURLConnection? = null
    }

    companion object {
        private const val MIN_VALID_SIZE = 1024L
        private const val CONNECT_TIMEOUT_MS = 15_000
        private const val READ_TIMEOUT_MS = 30_000
        private const val FREE_SPACE_MARGIN_BYTES = 32L * 1024 * 1024

        @Volatile
        private var instance: AssetDownloadManager? = null

        fun get(context: Context): AssetDownloadManager {
            return instance ?: synchronized(this) {
                instance ?: AssetDownloadManager(context).also { instance = it }
            }
        }
    }

    /** Đọc trạng thái tải của một file đích (an toàn để gọi trong Compose). */
    fun stateFor(destFile: File): DownloadState? = states[destFile.absolutePath]

    /** File đích đang được tải hay không. */
    fun isDownloading(destFile: File): Boolean =
        synchronized(lock) { tasks.containsKey(destFile.absolutePath) }

    /** Các file đích đang tải (dùng để tránh xoá nhầm khi dọn dẹp). */
    fun activeDestFiles(): List<File> =
        synchronized(lock) { tasks.values.map { it.destFile } }

    /** Các file .part đang được ghi (dùng để tránh xoá nhầm khi dọn dẹp). */
    fun activeTempPaths(): Set<String> =
        synchronized(lock) { tasks.values.map { it.tempFile.absolutePath }.toSet() }

    /** Kiểm tra có kết nối mạng không. */
    fun isOnline(): Boolean {
        val cm = appContext.getSystemService(Context.CONNECTIVITY_SERVICE) as? ConnectivityManager
            ?: return false
        return try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
                val network = cm.activeNetwork ?: return false
                val caps = cm.getNetworkCapabilities(network) ?: return false
                caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
            } else {
                @Suppress("DEPRECATION")
                cm.activeNetworkInfo?.isConnected == true
            }
        } catch (_: Exception) {
            false
        }
    }

    /**
     * Tải file từ url về destFile.
     *
     * @param expectedSize Kích thước chính xác mong đợi (preset), -1 nếu không biết.
     * @param overwriteExisting true: luôn tải đè kể cả khi destFile đã hợp lệ.
     */
    fun download(
        url: String,
        destFile: File,
        expectedSize: Long = -1L,
        overwriteExisting: Boolean = false,
    ) {
        val key = destFile.absolutePath
        val fileName = destFile.name
        val knownTotal = if (expectedSize > 0L) expectedSize else -1L

        fun failNow(message: String) {
            post {
                states[key] = DownloadState(
                    key = key,
                    fileName = fileName,
                    destPath = key,
                    url = url,
                    status = DownloadStatus.FAILED,
                    downloadedBytes = 0L,
                    totalBytes = knownTotal,
                    error = message,
                )
            }
        }

        if (url.isBlank()) {
            failNow("URL tải file rỗng.")
            return
        }
        if (!isOnline()) {
            failNow("Không có kết nối mạng. Hãy kiểm tra Wi-Fi/dữ liệu di động rồi thử lại.")
            return
        }
        val parent = destFile.parentFile
        if (parent == null || (!parent.exists() && !parent.mkdirs())) {
            failNow("Không thể tạo thư mục lưu file. Hãy cấp quyền truy cập bộ nhớ.")
            return
        }
        val existingDestSize = if (destFile.isFile) destFile.length() else 0L
        if (!overwriteExisting && destFile.isFile && existingDestSize > MIN_VALID_SIZE &&
            (expectedSize <= 0L || existingDestSize == expectedSize)
        ) {
            post {
                states[key] = DownloadState(
                    key = key,
                    fileName = fileName,
                    destPath = key,
                    url = url,
                    status = DownloadStatus.SUCCESS,
                    downloadedBytes = existingDestSize,
                    totalBytes = existingDestSize,
                )
            }
            return
        }

        val tempFile = File(parent, destFile.name + ".part")
        var existingTemp = if (tempFile.isFile) tempFile.length() else 0L
        if (existingTemp > 0L && expectedSize > 0L && existingTemp >= expectedSize) {
            // .part đã đủ hoặc vượt kích thước dự kiến -> có thể hỏng, tải lại từ đầu.
            try {
                tempFile.delete()
            } catch (_: Exception) {
            }
            existingTemp = 0L
        }

        val remainingBytes = if (expectedSize > 0L) {
            (expectedSize - existingTemp).coerceAtLeast(0L)
        } else {
            0L
        }
        val requiredSpace = remainingBytes + FREE_SPACE_MARGIN_BYTES
        val usableSpace = try {
            parent.usableSpace
        } catch (_: Exception) {
            0L
        }
        if (usableSpace > 0L && usableSpace < requiredSpace) {
            failNow(
                "Không đủ dung lượng trống: cần thêm ${formatBytes(requiredSpace)}, " +
                    "chỉ còn ${formatBytes(usableSpace)}. Hãy dọn bớt bộ nhớ rồi thử lại."
            )
            return
        }

        val task = DownloadTask(key = key, destFile = destFile, tempFile = tempFile)
        synchronized(lock) {
            if (tasks.containsKey(key)) return
            tasks[key] = task
        }
        post {
            states[key] = DownloadState(
                key = key,
                fileName = fileName,
                destPath = key,
                url = url,
                status = DownloadStatus.RUNNING,
                downloadedBytes = existingTemp,
                totalBytes = knownTotal,
            )
        }

        val thread = Thread(
            { runDownload(task, url, expectedSize, existingTemp, knownTotal) },
            "AssetDownload-$fileName",
        )
        thread.isDaemon = true
        thread.start()
    }

    /** Huỷ phiên tải của file đích (nếu có). File .part sẽ được xoá. */
    fun cancel(destFile: File) {
        val key = destFile.absolutePath
        val task = synchronized(lock) { tasks[key] } ?: return
        task.cancelled = true
        try {
            task.connection?.disconnect()
        } catch (_: Exception) {
        }
    }

    /** Xoá trạng thái lỗi / trạng thái cũ của một file (không tác động file đang tải). */
    fun clearState(destFile: File) {
        val key = destFile.absolutePath
        synchronized(lock) {
            if (tasks.containsKey(key)) return
        }
        post { states.remove(key) }
    }

    /** Xoá mọi trạng thái đã kết thúc (giữ lại các phiên đang tải). */
    fun clearFinishedStates() {
        post {
            val activeKeys = synchronized(lock) { tasks.keys.toSet() }
            val finished = states.keys.filter { it !in activeKeys }
            finished.forEach { states.remove(it) }
        }
    }

    private fun runDownload(
        task: DownloadTask,
        url: String,
        expectedSize: Long,
        initialExisting: Long,
        initialTotal: Long,
    ) {
        val key = task.key
        val destFile = task.destFile
        val tempFile = task.tempFile
        val fileName = destFile.name

        var connection: HttpURLConnection? = null
        var input: InputStream? = null
        var output: FileOutputStream? = null
        var currentDownloaded = initialExisting
        var currentTotal = initialTotal
        var terminalPosted = false
        var downloaded = initialExisting
        var total = initialTotal

        fun publish(
            status: DownloadStatus,
            downloadedNow: Long,
            totalNow: Long,
            error: String?,
            terminal: Boolean,
        ) {
            val state = DownloadState(
                key = key,
                fileName = fileName,
                destPath = destFile.absolutePath,
                url = url,
                status = status,
                downloadedBytes = downloadedNow.coerceAtLeast(0L),
                totalBytes = if (totalNow > 0L) totalNow else -1L,
                error = error,
            )
            post { states[key] = state }
            if (terminal) terminalPosted = true
        }

        fun fail(message: String, deletePartial: Boolean = false) {
            if (deletePartial) {
                try {
                    if (tempFile.exists()) tempFile.delete()
                } catch (_: Exception) {
                }
            }
            publish(DownloadStatus.FAILED, currentDownloaded, currentTotal, message, terminal = true)
        }

        fun closeStreams() {
            try {
                output?.flush()
            } catch (_: Exception) {
            }
            try {
                output?.close()
            } catch (_: Exception) {
            }
            output = null
            try {
                input?.close()
            } catch (_: Exception) {
            }
            input = null
        }

        try {
            if (task.cancelled) {
                publish(DownloadStatus.CANCELLED, currentDownloaded, currentTotal, null, terminal = true)
                return
            }

            val conn = URL(url).openConnection() as HttpURLConnection
            connection = conn
            task.connection = conn
            if (task.cancelled) {
                publish(DownloadStatus.CANCELLED, currentDownloaded, currentTotal, null, terminal = true)
                return
            }
            conn.connectTimeout = CONNECT_TIMEOUT_MS
            conn.readTimeout = READ_TIMEOUT_MS
            conn.instanceFollowRedirects = true
            conn.requestMethod = "GET"
            conn.setRequestProperty("Accept-Encoding", "identity")
            if (initialExisting > 0L) {
                conn.setRequestProperty("Range", "bytes=$initialExisting-")
            }
            conn.connect()
            if (task.cancelled) {
                publish(DownloadStatus.CANCELLED, currentDownloaded, currentTotal, null, terminal = true)
                return
            }

            val code = conn.responseCode
            var append = false
            when {
                code == HttpURLConnection.HTTP_PARTIAL && initialExisting > 0L -> {
                    append = true
                }
                code == HttpURLConnection.HTTP_OK -> {
                    if (initialExisting > 0L) {
                        try {
                            tempFile.delete()
                        } catch (_: Exception) {
                        }
                    }
                    downloaded = 0L
                    currentDownloaded = 0L
                    append = false
                }
                code == 416 && initialExisting > 0L -> {
                    try {
                        tempFile.delete()
                    } catch (_: Exception) {
                    }
                    fail("File tải dở không còn khớp máy chủ (HTTP 416). Đã xoá phần dở, hãy bấm Tải lại.")
                    return
                }
                else -> {
                    fail(
                        "Máy chủ trả về lỗi HTTP $code. Kiểm tra lại link tải hoặc thử lại sau.",
                    )
                    return
                }
            }

            val contentType = (conn.contentType ?: "").lowercase(Locale.US)
            if (contentType.startsWith("text/") ||
                contentType.contains("json") ||
                contentType.contains("html")
            ) {
                fail(
                    "Máy chủ trả về nội dung không phải file tải (${conn.contentType}). " +
                        "Có thể link sai hoặc bị chặn.",
                    deletePartial = true,
                )
                return
            }

            val contentLength = conn.contentLengthLong
            val serverTotal = if (append && contentLength > 0L) {
                downloaded + contentLength
            } else {
                contentLength
            }
            if (expectedSize > 0L && serverTotal > 0L && serverTotal != expectedSize) {
                fail(
                    "Kích thước file trên máy chủ (${formatBytes(serverTotal)}) khác dự kiến " +
                        "(${formatBytes(expectedSize)}). Có thể file đã thay đổi hoặc link tải sai.",
                    deletePartial = true,
                )
                return
            }
            total = when {
                expectedSize > 0L -> expectedSize
                serverTotal > 0L -> serverTotal
                else -> -1L
            }
            currentTotal = total
            currentDownloaded = downloaded

            publish(DownloadStatus.RUNNING, downloaded, total, null, terminal = false)

            val inStream = conn.inputStream
            input = inStream
            val outStream = FileOutputStream(tempFile, append)
            output = outStream
            val buffer = ByteArray(64 * 1024)
            var lastReportedAt = 0L
            var checkedHeader = false
            val checkHeader = !append && downloaded == 0L

            while (true) {
                if (task.cancelled) break
                val read = inStream.read(buffer)
                if (read == -1) break
                if (read == 0) continue
                if (checkHeader && !checkedHeader) {
                    checkedHeader = true
                    if (looksLikeHtml(buffer, read)) {
                        fail(
                            "Máy chủ trả về trang HTML thay vì file tài nguyên. Kiểm tra lại link tải.",
                            deletePartial = true,
                        )
                        return
                    }
                }
                outStream.write(buffer, 0, read)
                downloaded += read
                currentDownloaded = downloaded
                val now = System.currentTimeMillis()
                val pct = if (total > 0L) {
                    ((downloaded * 100L) / total).toInt().coerceIn(0, 100)
                } else {
                    -1
                }
                if (now - lastReportedAt >= 120L || (total > 0L && pct >= 100)) {
                    lastReportedAt = now
                    publish(DownloadStatus.RUNNING, downloaded, total, null, terminal = false)
                }
            }
            closeStreams()

            if (task.cancelled) {
                publish(DownloadStatus.CANCELLED, downloaded, total, null, terminal = true)
                return
            }

            val finalSize = if (tempFile.isFile) tempFile.length() else 0L
            currentDownloaded = finalSize
            publish(DownloadStatus.VERIFYING, finalSize, total, null, terminal = false)

            if (expectedSize > 0L && finalSize != expectedSize) {
                if (finalSize < expectedSize) {
                    fail(
                        "File tải về chưa đầy đủ (${formatBytes(finalSize)}/${formatBytes(expectedSize)}). " +
                            "Phần đã tải được giữ lại, bấm Tải lại để tải tiếp.",
                        deletePartial = false,
                    )
                } else {
                    fail(
                        "File tải về lớn hơn kích thước dự kiến " +
                            "(${formatBytes(finalSize)}/${formatBytes(expectedSize)}). Đã xoá file lỗi, hãy tải lại.",
                        deletePartial = true,
                    )
                }
                return
            }
            if (serverTotal > 0L && finalSize != serverTotal) {
                if (finalSize < serverTotal) {
                    fail(
                        "File tải về chưa đầy đủ (${formatBytes(finalSize)}/${formatBytes(serverTotal)}). " +
                            "Phần đã tải được giữ lại, bấm Tải lại để tải tiếp.",
                        deletePartial = false,
                    )
                } else {
                    fail(
                        "File tải về lớn hơn kích thước máy chủ báo " +
                            "(${formatBytes(finalSize)}/${formatBytes(serverTotal)}). Đã xoá file lỗi, hãy tải lại.",
                        deletePartial = true,
                    )
                }
                return
            }
            if (finalSize <= MIN_VALID_SIZE) {
                fail("File tải về rỗng hoặc quá nhỏ ($finalSize bytes).", deletePartial = true)
                return
            }
            val headerError = validateFileHeader(tempFile, fileName)
            if (headerError != null) {
                fail(headerError, deletePartial = true)
                return
            }
            if (task.cancelled) {
                publish(DownloadStatus.CANCELLED, finalSize, total, null, terminal = true)
                return
            }

            try {
                if (destFile.exists()) destFile.delete()
            } catch (_: Exception) {
            }
            if (!tempFile.renameTo(destFile)) {
                try {
                    tempFile.copyTo(destFile, overwrite = true)
                    tempFile.delete()
                } catch (e: Exception) {
                    try {
                        if (destFile.exists()) destFile.delete()
                    } catch (_: Exception) {
                    }
                    fail(
                        "Không thể ghi file đích: ${e.message ?: e.javaClass.simpleName}",
                        deletePartial = true,
                    )
                    return
                }
            }
            if (task.cancelled) {
                try {
                    if (destFile.exists()) destFile.delete()
                } catch (_: Exception) {
                }
                publish(DownloadStatus.CANCELLED, finalSize, finalSize, null, terminal = true)
                return
            }
            publish(DownloadStatus.SUCCESS, finalSize, finalSize, null, terminal = true)
        } catch (e: SocketTimeoutException) {
            if (task.cancelled) {
                publish(DownloadStatus.CANCELLED, currentDownloaded, currentTotal, null, terminal = true)
            } else {
                fail(
                    "Quá thời gian chờ dữ liệu (mạng chậm hoặc mất kết nối). " +
                        "Phần đã tải sẽ được giữ lại để tải tiếp khi thử lại."
                )
            }
        } catch (e: UnknownHostException) {
            if (task.cancelled) {
                publish(DownloadStatus.CANCELLED, currentDownloaded, currentTotal, null, terminal = true)
            } else {
                fail(
                    "Không kết nối được máy chủ (${e.message ?: "lỗi DNS"}). " +
                        "Hãy kiểm tra mạng rồi thử lại."
                )
            }
        } catch (e: SSLException) {
            if (task.cancelled) {
                publish(DownloadStatus.CANCELLED, currentDownloaded, currentTotal, null, terminal = true)
            } else {
                fail("Lỗi bảo mật kết nối HTTPS: ${e.message ?: e.javaClass.simpleName}")
            }
        } catch (e: IOException) {
            if (task.cancelled) {
                publish(DownloadStatus.CANCELLED, currentDownloaded, currentTotal, null, terminal = true)
            } else {
                fail(
                    "Lỗi mạng khi tải file: ${e.message ?: e.javaClass.simpleName}. " +
                        "Phần đã tải sẽ được giữ lại để tải tiếp khi thử lại."
                )
            }
        } catch (e: Exception) {
            if (task.cancelled) {
                publish(DownloadStatus.CANCELLED, currentDownloaded, currentTotal, null, terminal = true)
            } else {
                fail("Lỗi tải file: ${e.message ?: e.javaClass.simpleName}")
            }
        } finally {
            closeStreams()
            try {
                connection?.disconnect()
            } catch (_: Exception) {
            }
            synchronized(lock) {
                if (task.connection === connection) task.connection = null
                if (tasks[key] === task) tasks.remove(key)
            }
            if (task.cancelled) {
                try {
                    if (tempFile.exists()) tempFile.delete()
                } catch (_: Exception) {
                }
                if (!terminalPosted) {
                    publish(DownloadStatus.CANCELLED, currentDownloaded, currentTotal, null, terminal = true)
                }
            }
        }
    }

    private fun validateFileHeader(file: File, fileName: String): String? {
        val header = try {
            val buf = ByteArray(512)
            file.inputStream().use { stream ->
                val n = stream.read(buf)
                if (n <= 0) return "File tải về rỗng."
                buf.copyOf(n)
            }
        } catch (e: Exception) {
            return "Không đọc được file vừa tải: ${e.message ?: e.javaClass.simpleName}"
        }
        if (looksLikeHtml(header, header.size)) {
            return "File tải về là trang HTML, không phải tài nguyên hợp lệ. Kiểm tra lại link tải."
        }
        if (fileName.endsWith(".sf2", ignoreCase = true)) {
            val isRiff = header.size >= 4 &&
                header[0] == 'R'.code.toByte() &&
                header[1] == 'I'.code.toByte() &&
                header[2] == 'F'.code.toByte() &&
                header[3] == 'F'.code.toByte()
            if (!isRiff) {
                return "File SF2 không hợp lệ (thiếu header RIFF). Có thể link tải sai hoặc file bị hỏng."
            }
        }
        return null
    }

    private fun looksLikeHtml(buffer: ByteArray, length: Int): Boolean {
        val sample = String(buffer, 0, minOf(length, 512), Charsets.ISO_8859_1)
            .trimStart()
            .lowercase(Locale.US)
        return sample.startsWith("<!doctype html") ||
            sample.startsWith("<html") ||
            sample.startsWith("<head") ||
            sample.startsWith("<body") ||
            sample.startsWith("<?xml")
    }

    private fun formatBytes(bytes: Long): String {
        if (bytes < 0L) return "—"
        if (bytes < 1024L) return "$bytes B"
        val units = arrayOf("KB", "MB", "GB", "TB")
        var value = bytes.toDouble()
        var unitIndex = -1
        while (value >= 1024.0 && unitIndex < units.lastIndex) {
            value /= 1024.0
            unitIndex++
        }
        return String.format(Locale.US, "%.1f %s", value, units[unitIndex])
    }

    private fun post(block: () -> Unit) {
        if (Looper.myLooper() == Looper.getMainLooper()) {
            block()
        } else {
            mainHandler.post(block)
        }
    }
}
