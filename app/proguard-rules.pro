# Reglas ProGuard para SimpleIPTV
# Media3, OkHttp y Coil incluyen sus propias reglas consumer.

# Mantener mensajes de error legibles en los diagnósticos del reproductor
-keepattributes SourceFile,LineNumberTable

# OkHttp
-dontwarn okhttp3.**
-dontwarn okio.**
