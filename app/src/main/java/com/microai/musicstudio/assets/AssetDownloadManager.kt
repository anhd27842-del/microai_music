package com.microai.musicstudio.assets

import android.content.Context
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.Build
import android.os.Handler
import android.os.Looper
import java.io.File
import java.io.FileOutputStream
import java.io.InputStream
import java.net.HttpURLConnection
import java.net.URL

/**
 * Trình tải tài nguyên nhẹ (không cần OkHttp, dùng HttpURLConnection có sẵn trong Android).
 *
 * - Progress callback (downloaded, total) trên Main thread, có throttle để không lag UI.
 * - Lưu file .part rồi rename khi xong; hỗ trợ resume bằng HTTP Range nếu server cho phép.
 * - Verify kích thước theo Content-Length thực tế (hoặc expectedSize nếu server không trả).
 * - Hỗ trợ cancel() thực sự ngắt kết nối.
 */
class AssetDownloadManager private constructor(context: Context) {

    private val appContext = context.applicationContext
    private val mainHandler = Handler(Looper.getMainLooper())

    @Volatile private var activeConnection: HttpURLConnection? = null
    @Volatile private var cancelled = false
    private val lock = Any()

    companion object {
        private const val MIN_VALID_SIZE = 1024L

        @Volatile private var instance: AssetDownloadManager? = null

        fun get(context: Context): AssetDownloadManager {
            return instance ?: synchronized(this) {
                instance ?: AssetDownloadManager(context).also { instance = it }
            }
        }
    }

    /** Listener theo dõi tiến độ và kết quả tải. */
    interface Listener {
        fun onStart(fileName: String, totalBytes: Long)
        fun onProgress(downloaded: Long, totalBytes: Long)
        fun onSuccess(file: File)
        fun onFailure(error: String)
    }

    /** Kiểm tra có kết nối mạng không. */
    fun isOnline(): Boolean {
        val cm = appContext.getSystemService(Context.CONNECTIVITY_SERVICE) as? ConnectivityManager ?: return false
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
     * Nếu destFile đã tồn tại và có vẻ hợp lệ -> báo thành công ngay.
     */
    fun download(
        url: String,
        destFile: File,
        expectedSize: Long = -1,
        listener: Listener,
    ) {
        if (url.isBlank()) {
            post { listener.onFailure("URL tải file rỗng") }
            return
        }
        if (!isOnline()) {
            post { listener.onFailure("Không có kết nối mạng") }
            return
        }
        if (destFile.exists()) {
            val actual = destFile.length()
            // File đích chỉ được tạo sau khi đã verify kích thước ở lần tải trước.
            if (actual > MIN_VALID_SIZE && (expectedSize <= 0 || actual == expectedSize)) {
                post { listener.onSuccess(destFile) }
                return
            }
        }
        val parent = destFile.parentFile
        if (parent == null || (!parent.exists() && !parent.mkdirs())) {
            post { listener.onFailure("Không thể tạo thư mục lưu file. Hãy cấp quyền truy cập bộ nhớ.") }
            return
        }

        synchronized(lock) { cancelled = false }
        val tempFile = File(parent, destFile.name + ".part")

        val thread = Thread({
            var connection: HttpURLConnection? = null
            var input: InputStream? = null
            var output: FileOutputStream? = null
            var success = false
            try {
                var existing = if (tempFile.exists()) tempFile.length() else 0L
                if (existing > 0L && expectedSize > 0L && existing >= expectedSize) {
                    // File .part có vẻ đã đủ hoặc hỏng -> tải lại từ đầu.
                    tempFile.delete()
                    existing = 0L
                }

                val conn = URL(url).openConnection() as HttpURLConnection
                connection = conn
                synchronized(lock) {
                    if (cancelled) {
                        post { listener.onFailure("Đã hủy tải") }
                        return@Thread
                    }
                    activeConnection = conn
                }
                conn.connectTimeout = 15000
                conn.readTimeout = 45000
                conn.instanceFollowRedirects = true
                conn.requestMethod = "GET"
                conn.setRequestProperty("Accept-Encoding", "identity")
                if (existing > 0L) {
                    conn.setRequestProperty("Range", "bytes=$existing-")
                }
                conn.connect()

                val code = conn.responseCode
                var append = false
                when {
                    code == HttpURLConnection.HTTP_PARTIAL && existing > 0L -> {
                        append = true
                    }
                    code == HttpURLConnection.HTTP_OK -> {
                        if (existing > 0L) tempFile.delete()
                        existing = 0L
                        append = false
                    }
                    code == 416 && existing > 0L -> {
                        // File .part không còn khớp với file trên server: xoá để lần sau tải mới.
                        tempFile.delete()
                        post { listener.onFailure("File tải dở không còn khớp máy chủ (416). Đã xoá, hãy bấm Tải lại.") }
                        return@Thread
                    }
                    else -> {
                        post { listener.onFailure("Máy chủ trả về mã $code (không tải được file)") }
                        return@Thread
                    }
                }

                val contentLength = conn.contentLengthLong
                val serverTotal = if (append && contentLength > 0L) existing + contentLength else contentLength
                val total = when {
                    serverTotal > 0L -> serverTotal
                    expectedSize > 0L -> expectedSize
                    else -> -1L
                }
                post { listener.onStart(destFile.name, total) }

                input = conn.inputStream
                output = FileOutputStream(tempFile, append)
                val buffer = ByteArray(64 * 1024)
                var downloaded = existing
                var lastReportedPct = -1
                var lastReportedTime = 0L
                while (true) {
                    if (cancelled) break
                    val read = input.read(buffer)
                    if (read == -1) break
                    output.write(buffer, 0, read)
                    downloaded += read
                    val now = System.currentTimeMillis()
                    if (total > 0L) {
                        val pct = ((downloaded * 100L) / total).toInt()
                        if ((pct != lastReportedPct && now - lastReportedTime >= 80L) || pct == 100) {
                            lastReportedPct = pct
                            lastReportedTime = now
                            val d = downloaded
                            post { listener.onProgress(d, total) }
                        }
                    } else if (now - lastReportedTime >= 200L) {
                        lastReportedTime = now
                        val d = downloaded
                        post { listener.onProgress(d, -1L) }
                    }
                }
                try {
                    output.flush()
                } catch (_: Exception) {
                }
                try {
                    output.close()
                } catch (_: Exception) {
                }
                output = null
                try {
                    input.close()
                } catch (_: Exception) {
                }
                input = null

                if (cancelled) {
                    post { listener.onFailure("Đã hủy tải") }
                    return@Thread
                }

                val finalSize = tempFile.length()
                val lengthMismatch = when {
                    serverTotal > 0L -> finalSize != serverTotal
                    expectedSize > 0L -> finalSize != expectedSize
                    else -> false
                }
                if (lengthMismatch) {
                    tempFile.delete()
                    val wanted = if (serverTotal > 0L) serverTotal else expectedSize
                    post { listener.onFailure("File tải về không đầy đủ ($finalSize/$wanted bytes). Vui lòng thử lại.") }
                    return@Thread
                }
                if (finalSize <= MIN_VALID_SIZE) {
                    tempFile.delete()
                    post { listener.onFailure("File tải về rỗng hoặc không hợp lệ") }
                    return@Thread
                }

                if (destFile.exists()) destFile.delete()
                if (!tempFile.renameTo(destFile)) {
                    try {
                        tempFile.copyTo(destFile, overwrite = true)
                        tempFile.delete()
                    } catch (e: Exception) {
                        post { listener.onFailure("Không thể ghi file: ${e.message ?: e.javaClass.simpleName}") }
                        return@Thread
                    }
                }
                success = true
                post { listener.onSuccess(destFile) }
            } catch (e: Exception) {
                if (cancelled) {
                    post { listener.onFailure("Đã hủy tải") }
                } else {
                    post { listener.onFailure("Lỗi tải file: ${e.message ?: e.javaClass.simpleName}") }
                }
            } finally {
                try {
                    input?.close()
                } catch (_: Exception) {
                }
                try {
                    output?.close()
                } catch (_: Exception) {
                }
                try {
                    connection?.disconnect()
                } catch (_: Exception) {
                }
                synchronized(lock) {
                    if (activeConnection === connection) activeConnection = null
                }
                // Nếu tải lỗi giữa chừng, giữ .part để lần sau resume bằng Range.
                if (!success && cancelled) {
                    // Người dùng chủ động hủy: xóa phần dở để không để rác.
                    try {
                        if (tempFile.exists()) tempFile.delete()
                    } catch (_: Exception) {
                    }
                }
            }
        }, "AssetDownload-${destFile.name}")
        thread.isDaemon = true
        thread.start()
    }

    /** Hủy phiên tải hiện tại. */
    fun cancel() {
        cancelled = true
        synchronized(lock) {
            try {
                activeConnection?.disconnect()
            } catch (_: Exception) {
            }
            activeConnection = null
        }
    }

    private fun post(block: () -> Unit) {
        mainHandler.post(block)
    }
}
