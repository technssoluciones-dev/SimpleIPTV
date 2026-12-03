# Plan de Mejoras — SimpleIPTV

Prioridades: **P0** = hacerlo ya (bugs que un usuario ve en minutos) · **P1** = antes de publicar · **P2** = calidad/rendimiento · **P3** = futuro.

Cada mejora referencia su hallazgo en `INFORME_TESTEO.md` (H-xx).

---

## P0 — Correcciones críticas (≈ 1 día de trabajo)

### M1 · Recrear el reproductor al volver de segundo plano (H-01)
`PlayerActivity` libera el ExoPlayer en `onStop` pero nunca lo reconstruye → pantalla negra tras HOME. Añadir recreación en `onStart` igual que hace `MainActivity`:

```kotlin
// PlayerActivity.kt
private var pendingAutoplay = true

override fun onStart() {
    super.onStart()
    if (player == null) {
        player = ExoPlayer.Builder(this).build()
        playerView.player = player
        player?.addListener(playerListener)
        if (index in playlist.indices) {
            playIndex(index)          // re-prepara el canal actual
        } else {
            playIndex(0)
        }
    }
}
```
> Nota: `playIndex` ya reinicia `retries` y muestra el overlay; sirve tal cual para reanudar.

### M2 · Clave estable sin colisiones (H-02)
Con la lista actual, **236 de 4.704 canales comparten clave** → favoritos/recientes/recall saltan al canal equivocado. La solución mínima y compatible: mezclar la URL en la clave (así cada entrada es única), conservando la tolerancia a listas sin tvg-id:

```kotlin
// Channel.kt
val stableKey: String = run {
    val id = tvgId.trim()
    val urlPart = Integer.toHexString(url.hashCode())   // estable entre actualizaciones de la lista
    if (id.isNotBlank()) "id:$id@$urlPart"
    else "n:${normalize(name)}|g:${normalize(group)}@$urlPart"
}
```
- Favoritos y recientes **antiguos** dejan de coincidir (una sola vez): aceptable en v1.0; alternativamente migrar claves previas al arrancar quitando el sufijo `@...` para matching.
- Bonus: mostrar todas las variantes de un mismo `tvg-id` como entradas separadas ya funciona con esta clave.

### M3 · Silenciar el preview de la lista (H-04)
```kotlin
// MainActivity.onCreate(), justo tras crear el player de preview:
player?.volume = 0f
```
(El `PlayerActivity` usa otra instancia, no se afecta.)

### M4 · User-Agent en la reproducción (H-10)
Muchos servidores IPTV bloquean el UA por defecto de ExoPlayer ("funciona en VLC y no en la app"):

```kotlin
// StreamUtil.kt
fun httpDataSourceFactory(ua: String = "VLC/3.0.20 LibVLC/3.0.20") =
    DefaultHttpDataSource.Factory()
        .setUserAgent(ua)
        .setConnectTimeoutMs(10_000)
        .setReadTimeoutMs(15_000)

// PlayerActivity / MainActivity (al construir el player):
val mediaSourceFactory = DefaultMediaSourceFactory(httpDataSourceFactory())
player = ExoPlayer.Builder(this)
    .setMediaSourceFactory(mediaSourceFactory)
    .build()
```
Mejora adicional: leer `#EXTVLCOPT:http-user-agent` por canal (requiere guardar el atributo en `Channel` y pasar `MediaItem` con `MediaProperties`/headers por item).

### M5 · Restaurar el scroll al volver del reproductor (H-06)
```kotlin
// MainActivity.kt
private fun applyChannelList(list: List<Channel>, title: String, keepPosition: Boolean = false) {
    val first = (channelsRv.layoutManager as LinearLayoutManager)
        .findFirstVisibleItemPosition()
    visibleChannels = list
    headerTitle.text = getString(R.string.channel_list_count, title, list.size)
    channelAdapter.submit(list)
    channelsRv.scrollToPosition(if (keepPosition) first.coerceAtLeast(0) else 0)
}

override fun onResume() {
    super.onResume()
    if (this::channelAdapter.isInitialized && visibleChannels.isNotEmpty() && searchQuery == null) {
        applyChannelList(ChannelRepository.channelsFor(selectedTab), selectedTab, keepPosition = true)
    }
}
```

---

## P1 — Antes de publicar

### M6 · Tests unitarios reales en Kotlin (H-08)
Añadir a `app/build.gradle`:
```gradle
testImplementation 'junit:junit:4.13.2'
```
Y trasladar casi 1:1 los 24 casos ya validados en `testeo/pruebas/harness_parser.py` a `app/src/test/java/com/simpleiptv/player/parser/M3UParserTest.kt` (el parser es Kotlin puro, sin Android). Ejemplo:
```kotlin
class M3UParserTest {
    @Test fun `nombre con comas se conserva`() {
        val r = M3UParser.parse("#EXTINF:-1 group-title=\"Noticias\",Canal HD, Latino\nhttp://s/a.m3u8\n")
        assertEquals(1, r.channels.size)
        assertEquals("Canal HD, Latino", r.channels[0].name)
    }
    @Test fun `rtmp se descarta y no arrastra el nombre`() {
        val r = M3UParser.parse("#EXTINF:-1,Muerto\nrtmp://x/live\n#EXTINF:-1,Vivo\nhttp://s/ok.m3u8\n")
        assertEquals(1, r.channels.size); assertEquals(1, r.skipped)
        assertEquals("Vivo", r.channels[0].name)
    }
    // ... (17 casos de parser + 4 de Channel.normalize + 3 de StreamUtil.decodeText)
}
```
Y activarlo en CI: `gradle testDebugUnitTest assembleDebug`.

### M7 · Resolver la contradicción de la lista embebida (H-03)
Decidir una de dos rutas:
- **Ruta A (recomendada para publicar):** quitar `app/src/main/assets/lista_integrada.m3u` del APK → la app queda "neutral" como dice el README, y el flujo `SetupActivity` ya cubre la importación.
- **Ruta B:** mantenerla y documentar en README el origen de la lista y su fecha, añadiendo un aviso de que los enlaces son de terceros.
En ambos casos: el botón ↻ con `sourceUri="asset:..."` sigue funcionando (Ruta B) o pasa a requerir fuente (Ruta A ya la tiene).

### M8 · Reactivar lint (H-09)
```gradle
lint {
    abortOnError true
    checkReleaseBuilds true
    baseline file("lint-baseline.xml")   // se crea con: gradlew lintFix (revisar y limpiar)
}
```
Y en CI: `gradle lint testDebugUnitTest assembleDebug`.

### M9 · Arreglar el wrapper de Gradle (H-05) y usarlo en CI (H-22)
```powershell
gradle wrapper --gradle-version 8.7     # con cualquier Gradle 8.7+ instalado
git add gradle/wrapper/gradle-wrapper.jar
```
CI (`build-apk.yml`):
```yaml
- name: Compilar APK (debug)
  run: ./gradlew assembleDebug testDebugUnitTest --no-daemon
```

### M10 · Sincronizar búsqueda ↔ reproductor (H-07)
```kotlin
// MainActivity: al abrir un canal desde búsqueda, usa una categoría pseudo
private fun openPlayer(channel: Channel) {
    Prefs.lastChannelKey = channel.stableKey
    Prefs.pushRecent(channel.stableKey)
    val intent = Intent(this, PlayerActivity::class.java)
    intent.putExtra(PlayerActivity.EXTRA_CATEGORY, if (searchQuery != null) Categories.SEARCH else selectedTab)
    intent.putExtra(PlayerActivity.EXTRA_KEY, channel.stableKey)
    startActivity(intent)
}
// Categories: const val SEARCH = "Resultados"
// ChannelRepository.channelsFor(): case Categories.SEARCH -> (guardar los resultados de la última búsqueda)
```
Alternativa más simple: `PlayerActivity` recibe la lista completa como `ArrayList<Channel>` por extra (con 4.704 items es viable vía singleton en memoria, no por Intent).

### M11 · Canonicalizar pestañas de grupos (H-11)
```kotlin
// ChannelRepository.groups() → devolver claves canónicas:
fun groups(): List<String> = groups                       // tal cual para display
fun tabKey(group: String): String = Channel.normalize(group)   // "México" == "Mexico"
// channelsFor(): comparar tabKey(it.group) == tabKey(category)
// buildTabs(): deduplicar por tabKey y elegir como etiqueta la variante más frecuente
```

---

## P2 — Calidad y rendimiento

### M12 · ListAdapter + DiffUtil (H-13)
```kotlin
class ChannelAdapter(...) : ListAdapter<Channel, ChannelAdapter.ChannelViewHolder>(DIFF) {
    companion object {
        val DIFF = object : DiffUtil.ItemCallback<Channel>() {
            override fun areItemsTheSame(a: Channel, b: Channel) = a.stableKey == b.stableKey
            override fun areContentsTheSame(a: Channel, b: Channel) = a == b
        }
    }
    override fun onBindViewHolder(h: ChannelViewHolder, pos: Int, payloads: MutableList<Any>) {
        // con payload "selection": solo actualizar el typeface sin re-cargar el logo
    }
}
```
Beneficio medible con la lista real: 4.704 bindings por cada cambio de selección → 2.

### M13 · Cachear favoritos/recientes en Prefs (H-14)
```kotlin
private var favCache: MutableList<String>? = null
fun favorites(): MutableList<String> =
    favCache ?: jsonArrayToList("favorites").also { favCache = it }
private fun saveList(name: String, list: List<String>) { ... ; favCache = null }
```

### M14 · Deduplicar canales por URL (H-16, opcional)
En `M3UParser.parse`, tras construir `channels`: `distinctBy { it.url }` (guarda `skipped` antes para el reporte).

### M15 · Actualizar Media3 (H-19)
```gradle
implementation 'androidx.media3:media3-exoplayer:1.4.1'
implementation 'androidx.media3:media3-exoplayer-hls:1.4.1'
implementation 'androidx.media3:media3-exoplayer-dash:1.4.1'
implementation 'androidx.media3:media3-exoplayer-rtsp:1.4.1'
implementation 'androidx.media3:media3-ui:1.4.1'
```
Probar HLS con lista real tras el bump.

### M16 · UTF-16 sin BOM (H-12)
```kotlin
fun decodeText(bytes: ByteArray): String {
    // ... BOMs existentes ...
    // Heurística UTF-16 sin BOM: proporción alta de bytes 0x00 en posiciones alternas
    var zeros = 0
    val n = minOf(bytes.size, 4096)
    var i = 1
    while (i < n) { if (bytes[i] == 0.toByte()) zeros++; i += 2 }
    if (zeros > n / 4) return String(bytes, Charsets.UTF_16LE)
    // ... resto igual ...
}
```

### M17 · Cancelar descargas al salir (H-17)
Usar `okhttp-coroutines` o:
```kotlin
suspend fun loadFromUrl(...) = coroutineScope {
    val call = http.newCall(request)
    coroutineContext[Job]?.invokeOnCancellation { call.cancel() }
    call.execute().use { ... }
}
```

### M18 · Inmersive mode moderno (H-18) + badge de favorito (H-21)
- `WindowInsetsControllerCompat(window, decorView).apply { hide(systemBars()); systemBarsBehavior = BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE }`
- En `item_channel.xml` añadir `ImageView` (estrella) y en `onBindViewHolder`: `holder.fav.isVisible = Prefs.isFavorite(channel.stableKey)`.

### M19 · Limpiezas menores (H-15, H-20)
- Eliminar `Prefs.sourceName` o usarla para mostrar el origen en `MainActivity` (tooltip del botón ↻).
- `android:roundIcon="@mipmap/ic_launcher_round"` (generarlo en `gen_assets.py`), banner en 2 densidades.

---

## P3 — Roadmap (coherente con "Próximas fases" del README)

1. **EPG XMLTV**: parsear el `x-tvg-url` que ya traen las listas (la lista embebida referencia 100+ guías); programar "ahora emitiendo" en la lista y overlay.
2. **Favoritos con grupos personalizados** y orden manual (drag o mover con mando).
3. **Firmado de release** + versionado automático (sección 21 del pliego del proyecto).
4. **Panel web de administración** + activación de dispositivos.
5. **Catch-up / timeshift** si el servidor lo ofrece (atributos comunes en listas Xtream).
6. Telemetría local opcional (fallos de stream por canal) para ordenar "canales caídos" al final.

---

## Resumen de esfuerzo estimado

| Prioridad | Ítems | Esfuerzo |
|---|---|---|
| P0 | M1–M5 | ~1 día |
| P1 | M6–M11 | ~2 días |
| P2 | M12–M19 | ~2–3 días |
| P3 | Roadmap | según plan del proyecto |

Con P0+P1 la app queda estable para distribución real en TV Box.
