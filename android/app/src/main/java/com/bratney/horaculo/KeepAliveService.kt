package com.bratney.horaculo

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import android.os.PowerManager
import androidx.core.app.NotificationCompat
import androidx.core.app.ServiceCompat

/**
 * Mantiene viva la app mientras la web está grabando o subiendo un audio, aunque apagues la
 * pantalla o cambies de app. Android exige mostrar una notificación mientras está activo.
 * El análisis y la transcripción ya ocurren en tu servidor: esto solo cubre lo que depende
 * del móvil (micrófono y subida).
 */
class KeepAliveService : Service() {

    private var wakeLock: PowerManager.WakeLock? = null

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val text = intent?.getStringExtra(EXTRA_TEXT) ?: "Trabajando…"
        val mic = intent?.getBooleanExtra(EXTRA_MIC, false) ?: false
        val type = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            if (mic) ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE or ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC
            else ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC
        } else 0
        try {
            ServiceCompat.startForeground(this, NOTIFICATION_ID, notification(this, text), type)
        } catch (e: Exception) {
            // p. ej. sin permiso de micrófono: seguimos al menos con la subida
            ServiceCompat.startForeground(this, NOTIFICATION_ID, notification(this, text),
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC else 0)
        }
        if (wakeLock == null) {
            val pm = getSystemService(Context.POWER_SERVICE) as PowerManager
            // Máximo 1 hora por seguridad; la web lo suelta en cuanto termina
            wakeLock = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "horaculo:trabajo").apply { acquire(60 * 60 * 1000L) }
        }
        running = true
        return START_NOT_STICKY
    }

    override fun onDestroy() {
        wakeLock?.let { if (it.isHeld) it.release() }
        wakeLock = null
        running = false
        super.onDestroy()
    }

    companion object {
        private const val CHANNEL = "trabajo"
        private const val NOTIFICATION_ID = 7
        private const val EXTRA_TEXT = "text"
        private const val EXTRA_MIC = "mic"
        @Volatile var running = false
            private set

        private fun notification(ctx: Context, text: String): Notification {
            val nm = ctx.getSystemService(NotificationManager::class.java)
            if (nm.getNotificationChannel(CHANNEL) == null) {
                nm.createNotificationChannel(
                    NotificationChannel(CHANNEL, "Tareas en curso", NotificationManager.IMPORTANCE_LOW).apply {
                        description = "Aparece mientras Horaculo graba o sube un audio"
                        setShowBadge(false)
                    }
                )
            }
            val open = PendingIntent.getActivity(
                ctx, 0, Intent(ctx, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP),
                PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
            )
            return NotificationCompat.Builder(ctx, CHANNEL)
                .setSmallIcon(R.drawable.ic_notification)
                .setContentTitle("Horaculo")
                .setContentText(text)
                .setOngoing(true)
                .setOnlyAlertOnce(true)
                .setSilent(true)
                .setContentIntent(open)
                .setForegroundServiceBehavior(NotificationCompat.FOREGROUND_SERVICE_IMMEDIATE)
                .build()
        }

        /** Arranca o actualiza el servicio (solo se puede arrancar con la app delante). */
        fun update(ctx: Context, text: String, mic: Boolean) {
            val i = Intent(ctx, KeepAliveService::class.java).putExtra(EXTRA_TEXT, text).putExtra(EXTRA_MIC, mic)
            try {
                if (running) ctx.startService(i) else ctx.startForegroundService(i)
            } catch (e: Exception) {
                // Android no deja arrancarlo desde segundo plano: al menos actualizamos la notificación
                if (running) ctx.getSystemService(NotificationManager::class.java).notify(NOTIFICATION_ID, notification(ctx, text))
            }
        }

        fun stop(ctx: Context) {
            ctx.stopService(Intent(ctx, KeepAliveService::class.java))
        }
    }
}
