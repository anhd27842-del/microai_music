package com.microai.musicstudio.os

import android.content.Context
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import java.io.File

/**
 * WorkManager worker that pre-generates a studio track in the background
 * only when the device is charging and battery is not low.
 */
class GenerationWorker(
    appContext: Context,
    params: WorkerParameters,
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        return try {
            if (!Python.isStarted()) {
                Python.start(AndroidPlatform(applicationContext))
            }
            val mood = inputData.getString("mood") ?: "thư giãn"
            val key = inputData.getString("key") ?: "C"
            val bpm = inputData.getInt("bpm", 100)
            val inst = inputData.getString("instrument") ?: "piano"
            val groove = inputData.getString("groove") ?: "pop_straight"
            val dur = inputData.getFloat("duration", 12f)

            val outDir = File(applicationContext.filesDir, "background_tracks").apply { mkdirs() }
            val midiPath = File(outDir, "bg_${System.currentTimeMillis()}.mid").absolutePath

            val py = Python.getInstance()
            val core = py.getModule("music_engine.mobile_app_core")
            core.callAttr("generate_quick", mood, key, bpm, inst, groove, dur, midiPath)
            Result.success(workDataOf("midi_path" to midiPath))
        } catch (_: Exception) {
            Result.retry()
        }
    }

    companion object {
        private const val UNIQUE_WORK_NAME = "microai_charging_gen"

        fun enqueueWhenCharging(
            context: Context,
            mood: String,
            key: String,
            bpm: Int,
            instrument: String,
            groove: String,
            durationSec: Float = 12f,
        ) {
            val constraints = Constraints.Builder()
                .setRequiresCharging(true)
                .setRequiresBatteryNotLow(true)
                .build()

            val req = OneTimeWorkRequestBuilder<GenerationWorker>()
                .setConstraints(constraints)
                .setInputData(
                    workDataOf(
                        "mood" to mood,
                        "key" to key,
                        "bpm" to bpm,
                        "instrument" to instrument,
                        "groove" to groove,
                        "duration" to durationSec,
                    )
                )
                .build()

            WorkManager.getInstance(context).enqueueUniqueWork(
                UNIQUE_WORK_NAME,
                ExistingWorkPolicy.REPLACE,
                req,
            )
        }
    }
}
