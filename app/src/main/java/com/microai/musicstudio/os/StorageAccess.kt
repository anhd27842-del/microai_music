package com.microai.musicstudio.os

import android.Manifest
import android.app.Activity
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.provider.Settings
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat

/**
 * Quyền truy cập bộ nhớ công khai cho thư mục /storage/emulated/0/music_model/.
 *
 * - Android 11+ (API 30): cần "All files access" (MANAGE_EXTERNAL_STORAGE).
 * - Android 6–10 (API 23–29): cần quyền runtime WRITE_EXTERNAL_STORAGE.
 * - Không dùng Android/data hay filesDir cho model/SF2 để file luôn thấy được
 *   bằng trình quản lý file và không bị Android chặn.
 */
object StorageAccess {
    const val REQUEST_CODE_STORAGE = 4107

    fun hasStoragePermission(context: Context): Boolean {
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            try {
                Environment.isExternalStorageManager()
            } catch (_: Exception) {
                false
            }
        } else {
            ContextCompat.checkSelfPermission(
                context,
                Manifest.permission.WRITE_EXTERNAL_STORAGE,
            ) == PackageManager.PERMISSION_GRANTED
        }
    }

    fun requestStoragePermission(activity: Activity) {
        requestStoragePermission(activity as Context)
    }

    fun requestStoragePermission(context: Context) {
        if (hasStoragePermission(context)) return
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            val appIntent = Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION).apply {
                data = Uri.parse("package:${context.packageName}")
                if (context !is Activity) addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }
            try {
                context.startActivity(appIntent)
            } catch (_: Exception) {
                try {
                    val allFilesIntent = Intent(Settings.ACTION_MANAGE_ALL_FILES_ACCESS_PERMISSION)
                    if (context !is Activity) allFilesIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                    context.startActivity(allFilesIntent)
                } catch (_: Exception) {
                }
            }
        } else if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M && context is Activity) {
            // Android 6–10: cần cả đọc và ghi bộ nhớ công khai.
            ActivityCompat.requestPermissions(
                context,
                arrayOf(
                    Manifest.permission.WRITE_EXTERNAL_STORAGE,
                    Manifest.permission.READ_EXTERNAL_STORAGE,
                ),
                REQUEST_CODE_STORAGE,
            )
        }
    }
}
