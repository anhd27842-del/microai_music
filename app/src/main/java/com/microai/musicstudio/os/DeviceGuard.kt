package com.microai.musicstudio.os

import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.os.BatteryManager
import android.os.Build
import android.os.PowerManager

data class DeviceTelemetry(
    val batteryPct: Int?,
    val isCharging: Boolean,
    val thermalStatus: Int,
    val thermalLabel: String,
    val shouldThrottle: Boolean,
    val recommendedDurationSec: Int,
)

/**
 * OS-level device guard:
 *  - Reads battery percentage & charging state via BatteryManager
 *  - Monitors thermal status via PowerManager (API 29+) for thermal throttling
 */
object DeviceGuard {
    fun snapshot(context: Context): DeviceTelemetry {
        val bmIntent = context.registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
        val level = bmIntent?.getIntExtra(BatteryManager.EXTRA_LEVEL, -1) ?: -1
        val scale = bmIntent?.getIntExtra(BatteryManager.EXTRA_SCALE, -1) ?: -1
        val batteryPct = if (level >= 0 && scale > 0) (level * 100) / scale else null

        val status = bmIntent?.getIntExtra(BatteryManager.EXTRA_STATUS, -1) ?: -1
        val isCharging = status == BatteryManager.BATTERY_STATUS_CHARGING ||
            status == BatteryManager.BATTERY_STATUS_FULL

        val thermal = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            val pm = context.getSystemService(Context.POWER_SERVICE) as? PowerManager
            pm?.currentThermalStatus ?: PowerManager.THERMAL_STATUS_NONE
        } else {
            0
        }

        val thermalLabel = when (thermal) {
            0 -> "NOMINAL"
            1 -> "LIGHT"
            2 -> "MODERATE"
            3 -> "SEVERE"
            4 -> "CRITICAL"
            5 -> "EMERGENCY"
            6 -> "SHUTDOWN"
            else -> "NOMINAL"
        }

        val lowBattery = batteryPct != null && batteryPct < 20 && !isCharging
        val hotDevice = thermal >= 2
        val throttle = lowBattery || hotDevice

        return DeviceTelemetry(
            batteryPct = batteryPct,
            isCharging = isCharging,
            thermalStatus = thermal,
            thermalLabel = thermalLabel,
            shouldThrottle = throttle,
            recommendedDurationSec = when {
                thermal >= 3 -> 4
                throttle -> 6
                else -> 8
            },
        )
    }
}
