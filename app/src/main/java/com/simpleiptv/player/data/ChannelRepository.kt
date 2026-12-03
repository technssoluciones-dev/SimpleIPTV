package com.simpleiptv.player.data

import android.content.Context
import android.net.Uri
import com.simpleiptv.player.model.Categories
import com.simpleiptv.player.model.Channel
import com.simpleiptv.player.parser.M3UParser
import com.simpleiptv.player.util.StreamUtil
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.File
import java.security.MessageDigest
import java.util.concurrent.TimeUnit

data class LoadReport(
    val channels: Int,
    val groups: Int,
    val skipped: Int,
    val hash: String,
    val fromCache: Boolean,
    val message: String
)

/**
 * Fuente única de canales en memoria + caché local en disco.
 *
 * - La descarga se hace en segundo plano (Dispatchers.IO).
 * - El reemplazo de la caché es atómico: se escribe un archivo temporal y luego
 *   se renombra, de modo que una descarga fallida nunca destruye la lista vigente.
 * - Los favoritos/recientes viven en [Prefs] con claves estables, así que
 *   sobreviven a cualquier actualización de la lista.
 */
object ChannelRepository {

    @Volatile private var cache: List<Channel> = emptyList()
    @Volatile private var groups: List<String> = emptyList()

    /**
     * Cola exacta que el reproductor debe usar (incluye resultados de búsqueda o
     * la pestaña RECIENTES). Evita que al abrir un canal desde una búsqueda el
     * reproductor caiga en el canal 0 de otra categoría.
     */
    @Volatile var playbackQueue: List<Channel> = emptyList()

    private val http = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(30, TimeUnit.SECONDS)
        .build()

    /** Lista M3U opcional embebida en el APK (assets). */
    const val INTEGRATED_ASSET = "lista_integrada.m3u"

    fun channels(): List<Channel> = cache
    fun groups(): List<String> = groups

    fun hasIntegratedList(context: Context): Boolean = try {
        context.assets.list("")?.contains(INTEGRATED_ASSET) == true
    } catch (_: Exception) {
        false
    }

    fun channelsFor(category: String): List<Channel> = when {
        category == Categories.ALL -> cache
        category == Categories.FAV -> {
            val favs = Prefs.favorites().toHashSet()
            cache.filter { favs.contains(it.stableKey) }
        }
        category == Categories.REC -> {
            Prefs.recents().mapNotNull { key -> cache.firstOrNull { it.stableKey == key } }
        }
        else -> cache.filter { it.group.equals(category, ignoreCase = true) }
    }

    /** Carga silenciosa desde la caché local al arrancar. Devuelve true si hay canales. */
    suspend fun loadFromCache(context: Context): Boolean = withContext(Dispatchers.IO) {
        val file = cacheFile(context)
        if (!file.exists()) return@withContext false
        return@withContext try {
            val parsed = M3UParser.parse(file.readText())
            cache = parsed.channels
            groups = parsed.groups
            parsed.channels.isNotEmpty()
        } catch (_: Exception) {
            false
        }
    }

    /**
     * Garantiza que haya canales en memoria: caché local → lista integrada en el APK.
     * Devuelve true si se cargaron canales.
     */
    suspend fun ensureLoaded(context: Context): Boolean {
        if (cache.isNotEmpty()) return true
        if (loadFromCache(context)) return true
        if (hasIntegratedList(context)) {
            return loadFromAssets(context, INTEGRATED_ASSET).channels > 0
        }
        return false
    }

    /** Carga la lista embebida dentro del APK (assets/lista_integrada.m3u). */
    suspend fun loadFromAssets(context: Context, assetName: String): LoadReport =
        withContext(Dispatchers.IO) {
            try {
                val text = context.assets.open(assetName).use {
                    StreamUtil.decodeText(it.readBytes())
                }
                saveAndParse(context, text, urlSource = "", uriSource = "asset:$assetName")
            } catch (e: Exception) {
                LoadReport(0, 0, 0, "", false, e.message ?: "No se pudo leer la lista integrada")
            }
        }

    suspend fun loadFromUrl(context: Context, url: String): LoadReport = withContext(Dispatchers.IO) {
        try {
            val request = Request.Builder()
                .url(url)
                .header("User-Agent", "VLC/3.0.20 LibVLC/3.0.20")
                .build()
            http.newCall(request).execute().use { response ->
                if (!response.isSuccessful) {
                    return@withContext LoadReport(0, 0, 0, "", false, "HTTP ${response.code}")
                }
                val bytes = response.body?.bytes()
                    ?: return@withContext LoadReport(0, 0, 0, "", false, "Respuesta vacía")
                saveAndParse(context, StreamUtil.decodeText(bytes), urlSource = url, uriSource = "")
            }
        } catch (e: Exception) {
            LoadReport(0, 0, 0, "", false, e.message ?: "Error de red")
        }
    }

    suspend fun loadFromUri(context: Context, uri: Uri): LoadReport = withContext(Dispatchers.IO) {
        try {
            val bytes = context.contentResolver.openInputStream(uri)?.use { it.readBytes() }
                ?: return@withContext LoadReport(0, 0, 0, "", false, "No se pudo leer el archivo")
            saveAndParse(context, StreamUtil.decodeText(bytes), urlSource = "", uriSource = uri.toString())
        } catch (e: Exception) {
            LoadReport(0, 0, 0, "", false, e.message ?: "Error al leer archivo")
        }
    }

    private fun saveAndParse(context: Context, text: String, urlSource: String, uriSource: String): LoadReport {
        val parsed = M3UParser.parse(text)
        if (parsed.channels.isEmpty()) {
            return LoadReport(0, 0, parsed.skipped, "", false, "La lista no contiene canales válidos")
        }
        // Reemplazo atómico de la caché
        val tmp = File(context.filesDir, "playlist.tmp")
        val dst = cacheFile(context)
        tmp.writeText(text)
        if (!tmp.renameTo(dst)) {
            dst.writeText(text)
            tmp.delete()
        }
        Prefs.sourceUrl = urlSource
        Prefs.sourceUri = uriSource
        cache = parsed.channels
        groups = parsed.groups
        return LoadReport(
            channels = parsed.channels.size,
            groups = parsed.groups.size,
            skipped = parsed.skipped,
            hash = sha256(text),
            fromCache = false,
            message = "OK"
        )
    }

    fun cacheFile(context: Context): File = File(context.filesDir, "playlist.m3u")

    private fun sha256(text: String): String =
        MessageDigest.getInstance("SHA-256")
            .digest(text.toByteArray(Charsets.UTF_8))
            .joinToString("") { "%02x".format(it) }
}
