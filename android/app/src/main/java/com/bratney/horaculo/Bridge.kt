package com.bratney.horaculo

import android.content.ContentValues
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import android.util.Base64
import android.webkit.JavascriptInterface
import android.widget.Toast
import androidx.biometric.BiometricManager
import androidx.biometric.BiometricManager.Authenticators.BIOMETRIC_STRONG
import org.json.JSONObject

/**
 * Puente que la web de Horaculo ve como window.HoraculoAndroid.
 * Cada llamada comprueba que la página cargada es la de tu servidor: si por lo que sea
 * se cargara otra web, no podría usar la clave ni guardar ficheros.
 */
class Bridge(private val activity: MainActivity) {

    private val key get() = activity.deviceKey

    private fun allowed(): Boolean = activity.isTrustedPage()

    private fun json(vararg pairs: Pair<String, Any?>): String {
        val o = JSONObject()
        pairs.forEach { (k, v) -> o.put(k, v) }
        return o.toString()
    }

    @JavascriptInterface
    fun isAvailable(): Boolean =
        BiometricManager.from(activity).canAuthenticate(BIOMETRIC_STRONG) == BiometricManager.BIOMETRIC_SUCCESS

    @JavascriptInterface
    fun deviceId(): String = if (allowed()) key.deviceId() ?: "" else ""

    @JavascriptInterface
    fun deviceName(): String {
        val maker = Build.MANUFACTURER.replaceFirstChar { it.uppercase() }
        return if (Build.MODEL.startsWith(maker, ignoreCase = true)) Build.MODEL else "$maker ${Build.MODEL}"
    }

    @JavascriptInterface
    fun version(): String = BuildConfig.VERSION_NAME

    @JavascriptInterface
    fun createKey(): String {
        if (!allowed()) return json("ok" to false, "error" to "Página no permitida")
        if (!isAvailable()) return json("ok" to false, "error" to "Este móvil no tiene huella de clase fuerte configurada")
        return try {
            json("ok" to true, "publicKey" to key.create())
        } catch (e: Exception) {
            json("ok" to false, "error" to "No se pudo crear la clave: ${e.javaClass.simpleName}")
        }
    }

    @JavascriptInterface
    fun saveDevice(id: String) {
        if (allowed() && id.matches(Regex("^[a-f0-9]{32}$"))) key.saveDevice(id)
    }

    @JavascriptInterface
    fun forget() {
        if (allowed()) key.forget()
    }

    /** Firma el reto; si hace falta, pide la huella. Responde con window.__horaculoCallback(id, json). */
    @JavascriptInterface
    fun sign(nonce: String, callbackId: String) {
        if (!allowed() || !nonce.matches(Regex("^[A-Za-z0-9_-]{20,100}$")) || !callbackId.matches(Regex("^[a-z0-9]{1,40}$"))) {
            return
        }
        activity.runOnUiThread { activity.signWithFingerprint(nonce) { result -> activity.callback(callbackId, result) } }
    }

    @JavascriptInterface
    fun saveFile(name: String, mime: String, base64: String): String {
        if (!allowed()) return json("ok" to false, "error" to "Página no permitida")
        return try {
            val safeName = name.replace(Regex("[^A-Za-z0-9._-]"), "_").take(80)
            val bytes = Base64.decode(base64, Base64.DEFAULT)
            val values = ContentValues().apply {
                put(MediaStore.Downloads.DISPLAY_NAME, safeName)
                put(MediaStore.Downloads.MIME_TYPE, mime)
                put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/Horaculo")
            }
            val uri = activity.contentResolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values)
                ?: return json("ok" to false, "error" to "No se pudo crear el fichero")
            activity.contentResolver.openOutputStream(uri)?.use { it.write(bytes) }
            activity.runOnUiThread { Toast.makeText(activity, "Guardado en Descargas/Horaculo", Toast.LENGTH_LONG).show() }
            json("ok" to true)
        } catch (e: Exception) {
            json("ok" to false, "error" to "No se pudo guardar: ${e.javaClass.simpleName}")
        }
    }

    /** La web avisa de lo que está haciendo (grabar, subir). Lista vacía = nada en curso. */
    @JavascriptInterface
    fun setBusy(json: String) {
        if (!allowed()) return
        val o = runCatching { JSONObject(json) }.getOrNull() ?: return
        val labels = o.optJSONArray("labels")
        val list = (0 until (labels?.length() ?: 0)).map { labels!!.optString(it) }.filter { it.isNotBlank() }
        val mic = o.optBoolean("mic", false)
        activity.runOnUiThread {
            if (list.isEmpty()) KeepAliveService.stop(activity)
            else {
                activity.askNotificationPermissionOnce()
                KeepAliveService.update(activity, list.joinToString(" · ").take(120) + "…", mic)
            }
        }
    }

    @JavascriptInterface
    fun changeServer() {
        if (allowed()) activity.runOnUiThread { activity.showSetup(resetDevice = true) }
    }
}
