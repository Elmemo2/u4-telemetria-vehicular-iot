package com.example.eva2.alerts

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import android.os.VibrationEffect
import android.os.Vibrator
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import com.example.eva2.data.model.VehicleData

object AlertManager {
    private const val CHANNEL_ID = "eva3_alerts"
    private const val NOTIFICATION_ID = 1001
    private const val ALERT_COOLDOWN_MS = 60_000L
    private var lastAlertAt = 0L

    fun ensureChannel(context: Context) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return
        val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        val channel = NotificationChannel(
            CHANNEL_ID,
            "Alertas EVA3",
            NotificationManager.IMPORTANCE_HIGH
        ).apply {
            description = "Temperatura alta o combustible bajo"
            enableVibration(true)
        }
        manager.createNotificationChannel(channel)
    }

    fun canNotify(context: Context): Boolean {
        val permission = Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU ||
            ContextCompat.checkSelfPermission(
                context,
                Manifest.permission.POST_NOTIFICATIONS
            ) == PackageManager.PERMISSION_GRANTED
        return permission && NotificationManagerCompat.from(context).areNotificationsEnabled()
    }

    fun notify(context: Context, title: String, message: String) {
        ensureChannel(context)
        vibrate(context)
        if (!canNotify(context)) return

        val notification = NotificationCompat.Builder(context, CHANNEL_ID)
            .setSmallIcon(android.R.drawable.stat_sys_warning)
            .setContentTitle(title)
            .setContentText(message)
            .setStyle(NotificationCompat.BigTextStyle().bigText(message))
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setAutoCancel(true)
            .build()

        try {
            NotificationManagerCompat.from(context).notify(NOTIFICATION_ID, notification)
        } catch (_: SecurityException) {
            // Si el permiso fue revocado, la vibración ya se ejecutó.
        }
    }

    fun vibrate(context: Context) {
        val vibrator = context.getSystemService(Context.VIBRATOR_SERVICE) as? Vibrator ?: return
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            vibrator.vibrate(
                VibrationEffect.createOneShot(500, VibrationEffect.DEFAULT_AMPLITUDE)
            )
        } else {
            @Suppress("DEPRECATION")
            vibrator.vibrate(500)
        }
    }

    fun checkThresholds(
        context: Context,
        data: VehicleData,
        force: Boolean = false
    ): Boolean {
        val temperatureSupported = data.capabilities["temperature"] ?: true
        val fuelSupported = data.capabilities["fuel"] ?: true
        val temperatureHigh = temperatureSupported && data.engineTemperature > 90
        val fuelLow = fuelSupported && data.fuelLevel < 20
        if (!temperatureHigh && !fuelLow) return false

        val now = System.currentTimeMillis()
        if (!force && now - lastAlertAt < ALERT_COOLDOWN_MS) return false
        lastAlertAt = now

        val reasons = buildList {
            if (temperatureHigh) add("temperatura ${data.engineTemperature} °C")
            if (fuelLow) add("combustible ${data.fuelLevel} %")
        }
        notify(
            context,
            "Alerta del vehículo",
            "Umbral superado: ${reasons.joinToString(" y ")}"
        )
        return true
    }

    fun testAlert(context: Context) {
        notify(
            context,
            "Prueba de alerta EVA3",
            "El teléfono actúa como actuador: notificación y vibración."
        )
    }
}
