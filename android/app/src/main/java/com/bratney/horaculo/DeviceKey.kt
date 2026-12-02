package com.bratney.horaculo

import android.content.Context
import android.os.Build
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyPermanentlyInvalidatedException
import android.security.keystore.KeyProperties
import android.security.keystore.UserNotAuthenticatedException
import android.util.Base64
import java.security.KeyPairGenerator
import java.security.KeyStore
import java.security.PrivateKey
import java.security.Signature
import java.security.spec.ECGenParameterSpec

/**
 * Clave EC P-256 que vive en el Android Keystore (chip seguro / TEE).
 * La privada nunca sale del chip y solo firma durante unos segundos después de
 * verificar una huella (biometría de clase fuerte). Si se añaden huellas nuevas
 * al móvil, Android la invalida y hay que volver a activarla.
 */
class DeviceKey(context: Context) {

    class Invalidated : Exception()

    private val prefs = context.getSharedPreferences("horaculo_device", Context.MODE_PRIVATE)
    private val keyStore = KeyStore.getInstance(KEYSTORE).apply { load(null) }

    fun deviceId(): String? = prefs.getString(PREF_DEVICE, null)?.takeIf { hasKey() }

    fun hasKey(): Boolean = keyStore.containsAlias(ALIAS)

    /** Genera una clave nueva (borrando la anterior) y devuelve la pública en base64 (X.509 DER). */
    fun create(): String {
        forget()
        val builder = KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_SIGN)
            .setAlgorithmParameterSpec(ECGenParameterSpec("secp256r1"))
            .setDigests(KeyProperties.DIGEST_SHA256)
            .setUserAuthenticationRequired(true)
            .setInvalidatedByBiometricEnrollment(true)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            builder.setUserAuthenticationParameters(AUTH_WINDOW_SECONDS, KeyProperties.AUTH_BIOMETRIC_STRONG)
        } else {
            @Suppress("DEPRECATION")
            builder.setUserAuthenticationValidityDurationSeconds(AUTH_WINDOW_SECONDS)
        }
        val kpg = KeyPairGenerator.getInstance(KeyProperties.KEY_ALGORITHM_EC, KEYSTORE)
        kpg.initialize(builder.build())
        val pair = kpg.generateKeyPair()
        return Base64.encodeToString(pair.public.encoded, Base64.NO_WRAP)
    }

    fun saveDevice(id: String) {
        prefs.edit().putString(PREF_DEVICE, id).apply()
    }

    fun forget() {
        if (keyStore.containsAlias(ALIAS)) keyStore.deleteEntry(ALIAS)
        prefs.edit().remove(PREF_DEVICE).apply()
    }

    /**
     * Firma el reto del servidor. Devuelve null si hace falta pedir la huella primero.
     * Solo firma el formato fijo de login: la clave no sirve para firmar otra cosa.
     */
    @Throws(Invalidated::class)
    fun trySign(nonce: String): String? {
        val id = deviceId() ?: throw Invalidated()
        val key = keyStore.getKey(ALIAS, null) as? PrivateKey ?: throw Invalidated()
        val message = "horaculo-device-login\n$id\n$nonce".toByteArray(Charsets.UTF_8)
        return try {
            val sig = Signature.getInstance("SHA256withECDSA")
            sig.initSign(key)
            sig.update(message)
            Base64.encodeToString(sig.sign(), Base64.NO_WRAP)
        } catch (e: KeyPermanentlyInvalidatedException) {
            throw Invalidated()
        } catch (e: UserNotAuthenticatedException) {
            null
        } catch (e: java.security.SignatureException) {
            // Algunos fabricantes lanzan esto en vez de UserNotAuthenticated al caducar la ventana
            null
        }
    }

    companion object {
        private const val KEYSTORE = "AndroidKeyStore"
        private const val ALIAS = "horaculo_device_key"
        private const val PREF_DEVICE = "device_id"
        /** Segundos que la clave queda usable tras la huella (evita pedirla dos veces seguidas). */
        const val AUTH_WINDOW_SECONDS = 15
    }
}
