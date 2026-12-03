package com.bratney.horaculo

import android.Manifest
import android.annotation.SuppressLint
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Bundle
import android.os.SystemClock
import android.view.View
import android.view.WindowManager
import android.webkit.CookieManager
import android.webkit.PermissionRequest
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.EditText
import android.widget.TextView
import androidx.activity.OnBackPressedCallback
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.biometric.BiometricManager.Authenticators.BIOMETRIC_STRONG
import androidx.biometric.BiometricPrompt
import androidx.core.content.ContextCompat
import org.json.JSONObject

class MainActivity : AppCompatActivity() {

    lateinit var deviceKey: DeviceKey
        private set

    private lateinit var web: WebView
    private lateinit var lockView: View
    private lateinit var setupView: View
    private lateinit var offlineView: View

    private val prefs by lazy { getSharedPreferences("horaculo", MODE_PRIVATE) }
    private var serverOrigin: String? = null

    /** Origen de la página actual; lo lee el puente JS desde otro hilo. */
    @Volatile private var pageOrigin: String? = null

    private var pausedAt = 0L
    private var locked = false
    private val queuedSigns = mutableListOf<Pair<String, (JSONObject) -> Unit>>()
    private var fileCallback: ValueCallback<Array<Uri>>? = null
    private var pendingPermission: PermissionRequest? = null

    private val pickFile = registerForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        fileCallback?.onReceiveValue(uri?.let { arrayOf(it) })
        fileCallback = null
    }

    private val notifPermission = registerForActivityResult(ActivityResultContracts.RequestPermission()) { }

    /** Android 13+: pedir una vez permiso para la notificación de "tarea en curso". */
    fun askNotificationPermissionOnce() {
        if (android.os.Build.VERSION.SDK_INT < 33) return
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED) return
        if (prefs.getBoolean("asked_notifications", false)) return
        prefs.edit().putBoolean("asked_notifications", true).apply()
        notifPermission.launch(Manifest.permission.POST_NOTIFICATIONS)
    }

    private val micPermission = registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        pendingPermission?.let {
            if (granted) it.grant(arrayOf(PermissionRequest.RESOURCE_AUDIO_CAPTURE)) else it.deny()
        }
        pendingPermission = null
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Nada de capturas de pantalla ni miniaturas en "recientes"
        window.setFlags(WindowManager.LayoutParams.FLAG_SECURE, WindowManager.LayoutParams.FLAG_SECURE)
        setContentView(R.layout.activity_main)
        deviceKey = DeviceKey(this)

        web = findViewById(R.id.web)
        lockView = findViewById(R.id.lock)
        setupView = findViewById(R.id.setup)
        offlineView = findViewById(R.id.offline)

        findViewById<Button>(R.id.unlockBtn).setOnClickListener { promptUnlock() }
        findViewById<Button>(R.id.connectBtn).setOnClickListener { connect() }
        findViewById<Button>(R.id.retryBtn).setOnClickListener { offlineView.visibility = View.GONE; web.reload() }
        findViewById<Button>(R.id.changeServerBtn).setOnClickListener { showSetup(resetDevice = false) }

        configureWebView()

        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                if (web.canGoBack() && setupView.visibility != View.VISIBLE) web.goBack() else finish()
            }
        })

        serverOrigin = prefs.getString(PREF_SERVER, null)
        if (serverOrigin == null) {
            showSetup(resetDevice = false)
        } else {
            if (savedInstanceState == null) web.loadUrl(serverOrigin!!) else web.restoreState(savedInstanceState)
            if (deviceKey.deviceId() != null) lock()
        }
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun configureWebView() {
        WebView.setWebContentsDebuggingEnabled(BuildConfig.DEBUG)
        web.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            mediaPlaybackRequiresUserGesture = false
            allowFileAccess = false
            allowContentAccess = false
            mixedContentMode = WebSettings.MIXED_CONTENT_NEVER_ALLOW
            setSupportMultipleWindows(false)
            safeBrowsingEnabled = true
            userAgentString = "$userAgentString HoraculoAndroid/${BuildConfig.VERSION_NAME}"
        }
        CookieManager.getInstance().setAcceptCookie(true)
        CookieManager.getInstance().setAcceptThirdPartyCookies(web, false)
        web.addJavascriptInterface(Bridge(this), "HoraculoAndroid")

        web.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                val url = request.url
                if (originOf(url) == serverOrigin) return false
                // Cualquier otro enlace se abre fuera, en el navegador
                runCatching { startActivity(Intent(Intent.ACTION_VIEW, url)) }
                return true
            }

            override fun onPageStarted(view: WebView, url: String, favicon: android.graphics.Bitmap?) {
                pageOrigin = originOf(Uri.parse(url))
            }

            override fun doUpdateVisitedHistory(view: WebView, url: String, isReload: Boolean) {
                pageOrigin = originOf(Uri.parse(url))
            }

            override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) {
                if (request.isForMainFrame) {
                    showOffline("No llego a $serverOrigin (${error.description}).\n¿Tienes internet y está encendido el servidor?")
                }
            }
        }

        web.webChromeClient = object : WebChromeClient() {
            override fun onPermissionRequest(request: PermissionRequest) {
                runOnUiThread {
                    val wantsMic = PermissionRequest.RESOURCE_AUDIO_CAPTURE in request.resources
                    if (!wantsMic || originOf(request.origin) != serverOrigin) {
                        request.deny()
                        return@runOnUiThread
                    }
                    if (ContextCompat.checkSelfPermission(this@MainActivity, Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
                        request.grant(arrayOf(PermissionRequest.RESOURCE_AUDIO_CAPTURE))
                    } else {
                        pendingPermission = request
                        micPermission.launch(Manifest.permission.RECORD_AUDIO)
                    }
                }
            }

            override fun onShowFileChooser(view: WebView, callback: ValueCallback<Array<Uri>>, params: FileChooserParams): Boolean {
                fileCallback?.onReceiveValue(null)
                fileCallback = callback
                val accepts = params.acceptTypes.flatMap { it.split(",") }.map { it.trim() }.filter { it.isNotEmpty() }
                pickFile.launch(if (accepts.any { it.startsWith("audio") }) "audio/*" else accepts.firstOrNull() ?: "*/*")
                return true
            }
        }
    }

    // ---------- Servidor ----------

    private fun connect() {
        val input = findViewById<EditText>(R.id.serverInput).text.toString().trim().trimEnd('/')
        val error = findViewById<TextView>(R.id.setupError)
        val url = if (input.startsWith("http://") || input.startsWith("https://")) input else "https://$input"
        val parsed = Uri.parse(url)
        if (parsed.scheme != "https" || parsed.host.isNullOrBlank()) {
            error.text = "La dirección tiene que empezar por https:// (el micrófono y la huella necesitan HTTPS)."
            error.visibility = View.VISIBLE
            return
        }
        val origin = originOf(parsed)!!
        prefs.edit().putString(PREF_SERVER, origin).apply()
        serverOrigin = origin
        error.visibility = View.GONE
        setupView.visibility = View.GONE
        offlineView.visibility = View.GONE
        web.visibility = View.VISIBLE
        web.loadUrl(origin)
    }

    fun showSetup(resetDevice: Boolean) {
        if (resetDevice) {
            // La clave está ligada al servidor anterior
            deviceKey.forget()
            CookieManager.getInstance().removeAllCookies(null)
            web.clearHistory()
        }
        findViewById<EditText>(R.id.serverInput).setText(serverOrigin ?: "")
        offlineView.visibility = View.GONE
        lockView.visibility = View.GONE
        setupView.visibility = View.VISIBLE
        locked = false
    }

    private fun showOffline(message: String) {
        findViewById<TextView>(R.id.offlineText).text = message
        offlineView.visibility = View.VISIBLE
    }

    fun isTrustedPage(): Boolean {
        val server = serverOrigin ?: return false
        return pageOrigin == server
    }

    // ---------- Bloqueo con huella ----------

    override fun onPause() {
        super.onPause()
        pausedAt = SystemClock.elapsedRealtime()
    }

    override fun onResume() {
        super.onResume()
        val away = pausedAt > 0 && SystemClock.elapsedRealtime() - pausedAt > LOCK_AFTER_MS
        if (away && deviceKey.deviceId() != null && setupView.visibility != View.VISIBLE) lock()
    }

    private fun lock() {
        if (locked) return
        locked = true
        lockView.visibility = View.VISIBLE
        web.visibility = View.INVISIBLE
        lockView.post { promptUnlock() }
    }

    private fun unlock() {
        locked = false
        lockView.visibility = View.GONE
        web.visibility = View.VISIBLE
        // La web pidió entrar con huella mientras estaba bloqueada: la clave ya está desbloqueada
        val pending = queuedSigns.toList()
        queuedSigns.clear()
        pending.forEach { (nonce, done) -> signWithFingerprint(nonce, done) }
    }

    private fun promptUnlock() {
        biometric("Desbloquear Horaculo", onSuccess = { unlock() }, onFail = { _, _ -> /* sigue bloqueado */ })
    }

    private fun biometric(title: String, onSuccess: () -> Unit, onFail: (String, Boolean) -> Unit) {
        val prompt = BiometricPrompt(this, ContextCompat.getMainExecutor(this), object : BiometricPrompt.AuthenticationCallback() {
            override fun onAuthenticationSucceeded(result: BiometricPrompt.AuthenticationResult) = onSuccess()
            override fun onAuthenticationError(code: Int, msg: CharSequence) {
                val cancelled = code == BiometricPrompt.ERROR_USER_CANCELED || code == BiometricPrompt.ERROR_NEGATIVE_BUTTON ||
                    code == BiometricPrompt.ERROR_CANCELED
                onFail(msg.toString(), cancelled)
            }
        })
        val info = BiometricPrompt.PromptInfo.Builder()
            .setTitle(title)
            .setSubtitle("Usa tu huella")
            .setNegativeButtonText("Cancelar")
            .setAllowedAuthenticators(BIOMETRIC_STRONG)
            .build()
        prompt.authenticate(info)
    }

    /** Firma el reto del servidor; si la clave no está desbloqueada, pide la huella primero. */
    fun signWithFingerprint(nonce: String, done: (JSONObject) -> Unit) {
        if (locked) {
            // Evita dos diálogos de huella a la vez: se firma al desbloquear
            queuedSigns += nonce to done
            return
        }
        fun attempt(): JSONObject? = try {
            deviceKey.trySign(nonce)?.let { JSONObject().put("ok", true).put("signature", it) }
        } catch (e: DeviceKey.Invalidated) {
            JSONObject().put("ok", false).put("code", "invalidated")
        }

        attempt()?.let { done(it); return }
        biometric("Entrar en Horaculo", onSuccess = {
            done(attempt() ?: JSONObject().put("ok", false).put("code", "error").put("error", "La huella no desbloqueó la clave. Vuelve a intentarlo."))
        }, onFail = { msg, cancelled ->
            done(JSONObject().put("ok", false).put("code", if (cancelled) "cancelled" else "error").put("error", msg))
        })
    }

    fun callback(id: String, result: JSONObject) {
        // JSONObject.quote produce un literal JS seguro
        web.evaluateJavascript("window.__horaculoCallback && window.__horaculoCallback(${JSONObject.quote(id)}, ${JSONObject.quote(result.toString())})", null)
    }

    override fun onDestroy() {
        // Si se cierra la app del todo, no dejamos el servicio colgado (lo que ya se subió
        // sigue en el servidor y aparece en "Audios pendientes")
        if (!isChangingConfigurations) KeepAliveService.stop(this)
        super.onDestroy()
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        web.saveState(outState)
    }

    companion object {
        private const val PREF_SERVER = "server_origin"
        private const val LOCK_AFTER_MS = 60_000L

        fun originOf(uri: Uri?): String? {
            if (uri == null || uri.scheme == null || uri.host == null) return null
            val port = if (uri.port == -1 || (uri.scheme == "https" && uri.port == 443)) "" else ":${uri.port}"
            return "${uri.scheme}://${uri.host}$port"
        }
    }
}
