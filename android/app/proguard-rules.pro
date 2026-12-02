# Los métodos del puente JS se llaman por reflexión desde la web
-keepattributes JavascriptInterface
-keepclassmembers class com.bratney.horaculo.Bridge {
    @android.webkit.JavascriptInterface <methods>;
}
