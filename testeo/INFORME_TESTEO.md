# Informe de Testeo Profesional — SimpleIPTV

**Proyecto:** SimpleIPTV (reproductor IPTV para Android TV Box, Kotlin + Media3/ExoPlayer)
**Fecha:** 2026-11-26
**Versión analizada:** 1.0.0 (versionCode 1)
**Autor del testeo:** Sesión automatizada de QA (análisis estático + banco de pruebas de datos)

---

## 1. Resumen ejecutivo

| Área | Veredicto |
|---|---|
| Arquitectura y legibilidad | 🟢 Buena: capas claras (model / parser / data / ui / util), código corto y comentado |
| Parser M3U | 🟢 Robusto: 17/17 casos borde OK, rendimiento excelente |
| Lógica de favoritos/recientes | 🔴 Rota con listas reales: 236 de 4.704 canales (5%) comparten `stableKey` |
| Ciclo de vida del reproductor | 🔴 Bug: pantalla negra al volver de segundo plano |
| Experiencia de usuario (TV) | 🟡 3 bugs de UX (preview con audio, scroll perdido, búsqueda desincronizada) |
| Build y CI | 🟡 CI funciona, pero `gradlew` local roto (falta `gradle-wrapper.jar`) y lint desactivado |
| Tests automatizados | 🔴 Cero tests en el proyecto (sin `src/test`, sin JUnit) |
| Coherencia documentación ↔ app | 🔴 El README dice "sin listas embebidas" pero el APK lleva una de 1,1 MB con 4.704 canales |

**Conteo de hallazgos: 22** — 2 altos críticos de lógica, 1 alto de ciclo de vida, 8 medios, 11 bajos.
**Ningún hallazgo bloquea la compilación en CI.** El APK se genera correctamente vía GitHub Actions.

---

## 2. Alcance y metodología

### 2.1 Qué se probó
1. **Análisis estático completo** de los 8 archivos Kotlin, 7 layouts XML, manifest, temas, build.gradle (app y raíz), CI, ProGuard, wrapper y scripts (`tools/gen_assets.py`).
2. **Banco de pruebas de lógica** (port 1:1 del parser Kotlin a Python, verificable): 17 casos borde del parser, 4 de normalización de búsqueda, 3 de detección de codificación, 1 de rendimiento con 50.000 canales.
3. **Prueba con dato real**: la lista `assets/lista_integrada.m3u` embebida en el APK (1,1 MB, 4.704 canales) analizada con el mismo parser.

### 2.2 Limitaciones del entorno
- El equipo no tiene **JDK 17 ni Android SDK**, y `gradle/wrapper/gradle-wrapper.jar` no está presente → **no fue posible compilar el APK localmente** (hallazgo H-05). El build se valida por CI.
- No hay emulador/dispositivo conectado → no se ejecutaron pruebas instrumentadas ni de interfaz. Los hallazgos de UI se derivan del análisis estático del código.

### 2.3 Cómo reproducir las pruebas
```powershell
# Requiere Python 3.10+
python testeo\pruebas\harness_parser.py        # casos borde + rendimiento
python testeo\pruebas\analisis_lista_real.py   # análisis de la lista embebida
```
Resultados en `testeo\pruebas\resultados\` (JSON + Markdown).

---

## 3. Resultados del banco de pruebas

### 3.1 Parser M3U — 17/17 OK ✅

| # | Caso | Resultado |
|---|---|---|
| 1 | #EXTINF simple | ✅ |
| 2 | Nombre con comas (`Canal HD, Latino`) | ✅ |
| 3 | Atributo con comas (`group-title="Deportes, Federados"`) | ✅ |
| 4 | URL sin #EXTINF → nombre deducido de URL | ✅ |
| 5 | rtsp:// reproducible | ✅ |
| 6 | rtmp:// descartado + reset del EXTINF pendiente | ✅ |
| 7 | Línea basura se descarta y no arrastra el nombre | ✅ |
| 8 | #EXTVLCOPT / #KODIPROP / #EXTGRP ignorados | ✅ |
| 9 | Canal sin grupo → "Otros" | ✅ |
| 10 | Nombre vacío → fallback a tvg-name | ✅ |
| 11 | Nombre vacío sin tvg-name → fallback a URL | ✅ |
| 12 | Saltos CRLF | ✅ |
| 13 | #EXTINF en minúsculas (`#extinf`) | ✅ |
| 14 | Atributos con comillas simples (pérdida de atributos, no crash) | ✅ |
| 15 | Duplicados nombre+grupo → colisión de stableKey (esperada) | ✅ |
| 16 | Duplicados tvg-id → colisión de stableKey (esperada) | ✅ |
| 17 | Grupos que difieren solo en mayúsculas → 2 pestañas | ✅ |

### 3.2 Normalización de búsqueda — 4/4 OK ✅
`CANAL ÁÉ-ÍO → "canal ae io"`, `Fox   Sports HD+ → "fox sports hd"`, `Ñandú TV → "nandu tv"`, `Cine.Max → "cine max"`.

### 3.3 Detección de codificación — 2/3 ⚠️

| Caso | Resultado |
|---|---|
| BOM UTF-8 | ✅ |
| Latin-1 sin BOM (fallback ISO-8859-1) | ✅ |
| UTF-16 sin BOM | ⚠️ Limitación conocida: nombres rotos (H-12) |

### 3.4 Rendimiento
50.000 canales parseados en **0,28 s** con el port de referencia (Python). El parser Kotlin será igual o más rápido: **sin riesgo de ANR** con listas enormes. Con la lista real (4.704 canales): **54 ms**.

---

## 4. Análisis de la lista real embebida (dato real, 1,1 MB)

| Métrica | Valor |
|---|---|
| Canales parseados | **4.704** |
| Grupos (pestañas) | 145 |
| Líneas descartadas | 9 |
| Esquemas | 3.405 https · 1.298 http · 1 rtsp |
| Canales sin logo | 211 (4,5%) |
| Nombres con acentos (probaron el decoder) | 1.199 |
| URLs sin extensión conocida | 427 |
| **Claves estables duplicadas** | **100 claves · 236 canales afectados (5,0%)** |
| URLs duplicadas exactas | 98 (102 canales extra) |
| Pestañas duplicadas por acentos/mayúsculas | 2 pares: `Mexico/México`, `Peru/Perú` |

**La colisión de claves estables (H-02) no es teórica: ocurre con el 5% de los canales de la lista que se distribuye con la app.** Ejemplos reales: `id:WillowSports.us` (3 canales distintos), `id:FIFAPlus.uk`, `id:PTVSports.pk` (incluso mezcla un canal "CricBuzz" con "A Sports").

---

## 5. Catálogo de hallazgos

Severidades: 🔴 Alta · 🟠 Media · 🟡 Baja

### 🔴 H-01 — Pantalla negra al volver de segundo plano (PlayerActivity)
- **Dónde:** `app/src/main/java/com/simpleiptv/player/ui/PlayerActivity.kt:221-227`
- **Qué:** `onStop()` libera el ExoPlayer y lo pone en `null`, pero **no hay `onStart()`/`onResume()` que lo recree** (MainActivity sí lo hace, PlayerActivity no). Al pulsar HOME durante la reproducción y volver, la app queda en pantalla negra con el spinner congelado.
- **Reproducción:** reproducir canal → HOME → volver desde recientes → pantalla negra.
- **Corrección propuesta:** ver `MEJORAS.md` § M1.

### 🔴 H-02 — `stableKey` colisiona y rompe favoritos/recientes/recall
- **Dónde:** `app/src/main/java/com/simpleiptv/player/model/Channel.kt:20-22`, usos en `ChannelRepository.kt:59-66`, `PlayerActivity.kt:93`, `MainActivity.kt:150`
- **Qué:** la clave es `tvg-id` si existe, si no `nombre+grupo` normalizados. Con la lista embebida, **100 claves se repiten (236 canales)**: marcar favorito en uno lo marca en todos; `firstOrNull { it.stableKey == key }` y `indexOfFirst` eligen el **primer** canal con esa clave, no el que el usuario vio.
- **Corrección:** incluir la URL en la clave (ver `MEJORAS.md` § M2).

### 🔴 H-03 — Contradicción README ↔ contenido del APK (riesgo legal)
- **Dónde:** `README.md:10-11` vs `app/src/main/assets/lista_integrada.m3u`
- **Qué:** el README declara "no incluye ninguna lista M3U ni servidores de terceros… reproductor neutral", pero el APK contiene una lista de **4.704 canales de terceros** (epgshare01, Plex, Wurl, Amagi, etc.). Además `MainActivity` la auto-carga silenciosamente. Riesgo de redistribución de contenido ajeno y mala impresión si el canal es publicado.
- **Corrección:** decidir política: (a) quitar el asset del APK y mantener el flujo Setup, o (b) documentar explícitamente la lista integrada y su origen/licencia.

### 🟠 H-04 — Vista previa con audio sin silenciar
- **Dónde:** `MainActivity.kt:106-109 y 192-197`
- **Qué:** el preview lanza `playWhenReady = true` sin `volume = 0f`: al recorrer la lista con el mando, cada canal enfocado suena. Las apps de referencia (Tele Latino, etc.) silencian el preview.
- **Corrección:** `player?.volume = 0f` en `onCreate` (el reproductor a pantalla completa usa su propia instancia).

### 🟠 H-05 — `gradlew` roto: falta `gradle-wrapper.jar`
- **Dónde:** `gradle/wrapper/` (solo `gradle-wrapper.properties`) y `README.md:84-89`
- **Qué:** `gradlew.bat assembleDebug` falla en cualquier máquina sin Gradle instalado. El CI no lo detecta porque instala Gradle del sistema. El propio README lo admite y sugiere regenerarlo, pero el wrapper debería estar commiteado.
- **Corrección:** `gradle wrapper --gradle-version 8.7` y commitear `gradle/wrapper/gradle-wrapper.jar` (+ actualizar CI para usar `./gradlew`).

### 🟠 H-06 — Volver del reproductor pierde la posición del scroll
- **Dónde:** `MainActivity.kt:291-297` (`onResume`) → `applyChannelList()` → `channelsRv.scrollToPosition(0)`
- **Qué:** al cerrar el reproductor, `onResume` reconstruye la lista y devuelve el scroll arriba. Con 4.704 canales es una pérdida grande de contexto.
- **Corrección:** preservar la primera posición visible antes de re-submeter, o solo refrescar si cambió el conjunto (ver `MEJORAS.md` § M5).

### 🟠 H-07 — Búsqueda desincronizada con el reproductor
- **Dónde:** `MainActivity.kt:275-289` y `199-205`
- **Qué:** los resultados de búsqueda se muestran con las pestañas sin selección y `selectedTab` sigue siendo la categoría anterior; al abrir un canal, `EXTRA_CATEGORY` lleva la categoría original → ARRIBA/ABAJO en el reproductor recorre la categoría, no los resultados.
- **Corrección:** pasar a `PlayerActivity` la lista efectiva (p. ej. categoría pseudo `"Resultados"` con los canales de búsqueda).

### 🟠 H-08 — Cero tests automatizados
- **Dónde:** `app/build.gradle:42-62` (no hay `testImplementation`), no existe `app/src/test`
- **Qué:** la lógica más valiosa del proyecto (parser, claves estables, decodificación) es 100% unitariable y no tiene ni una prueba. Los 17 casos del banco (`testeo/pruebas/harness_parser.py`) están listos para portarse a Kotlin casi 1:1.
- **Corrección:** añadir JUnit + tests (ver `MEJORAS.md` § M6).

### 🟠 H-09 — Lint desactivado
- **Dónde:** `app/build.gradle:36-39` (`abortOnError false`, `checkReleaseBuilds false`)
- **Qué:** AndroidLint no protege nada; los errores de recursos/API pasarán a producción sin aviso.
- **Corrección:** activar lint con baseline y arreglar lo que reporte.

### 🟠 H-10 — Sin User-Agent en la reproducción
- **Dónde:** `StreamUtil.kt:12-21`; contraste con `ChannelRepository.kt:113` (UA VLC solo para descargar la lista)
- **Qué:** muchos servidores IPTV filtran por User-Agent al reproducir. La descarga de la lista finge ser VLC, pero ExoPlayer reproduce con su UA por defecto → canales que "funcionan en VLC y no en la app".
- **Corrección:** `DefaultHttpDataSource.Factory().setUserAgent(...)` en ambos players, idealmente leyendo `#EXTVLCOPT:http-user-agent` (ver `MEJORAS.md` § M4).

### 🟠 H-11 — Pestañas duplicadas por acentos/mayúsculas
- **Dónde:** `M3UParser.kt:80` (grupos distintos por cadena exacta) + `MainActivity.buildTabs()`
- **Qué (real):** `Mexico`/`México` y `Peru`/`Perú` generan dos pestañas para lo mismo. `channelsFor()` compara con `equals(ignoreCase=true)` pero sin quitar acentos, así que al pulsar cualquiera de las dos se muestran ambos grupos (funciona, pero duplica pestañas y confunde).
- **Corrección:** canonicalizar grupos con `Channel.normalize()` para la pestaña y filtrar con esa clave.

### 🟠 H-12 — UTF-16 sin BOM produce nombres rotos
- **Dónde:** `StreamUtil.decodeText()` (`StreamUtil.kt:28-45`)
- **Qué:** demostrado en pruebas: un archivo UTF-16LE sin BOM se decodifica como UTF-8/Latin-1 y los nombres salen ilegibles. Es poco frecuente, pero algunas listas antiguas lo usan.
- **Corrección:** heurística de bytes nulos alternados (`if (bytes.size > 64 && count(b'\x00') > bytes.size/4)` → UTF-16LE/BE).

### 🟡 H-13 — `notifyDataSetChanged` en todos los adapters
- **Dónde:** `Adapters.kt:27-36 y 83-88`
- **Qué:** con 4.704 canales, cada `submit`/`setSelected` re-vincula la lista completa (parpadeos, jank en TV Box baratos).
- **Corrección:** migrar a `ListAdapter` + `DiffUtil` y selecionar con payload/`notifyItemChanged`.

### 🟡 H-14 — `Prefs.favorites()` re-parsea JSON en cada llamada
- **Dónde:** `Prefs.kt:49-63`; llamadores: `buildTabs`, `channelsFor(FAV)`
- **Qué:** parseo repetido de JSON en operaciones de lista; con la lista real se llama varias veces por rebuild.
- **Corrección:** cachear en memoria e invalidar en escritura.

### 🟡 H-15 — `Prefs.sourceName` es código muerto
- **Dónde:** `Prefs.kt:32-34` — nunca se escribe ni lee en la app.
- **Corrección:** eliminar o usarla para mostrar el origen en la UI.

### 🟡 H-16 — 98 URLs duplicadas en la lista embebida
- **Qué:** canales repetidos (mismo stream dos veces). No rompe nada, pero infla la lista.
- **Corrección:** deduplicar opcionalmente por URL al parsear (configurable).

### 🟡 H-17 — Cancelación de descargas incompleta
- **Dónde:** `ChannelRepository.loadFromUrl` — la llamada OkHttp no se cancela si el Job de coroutine muere (salir de la app durante una descarga lenta la deja correr hasta el timeout).
- **Corrección:** registrar la `Call` con `job.invokeOnCancellation { call.cancel() }` (suspending `executeAsList`/`await`).

### 🟡 H-18 — APIs deprecadas para inmersive mode
- **Dónde:** `PlayerActivity.kt:211-219` (`systemUiVisibility`)
- **Corrección:** `WindowInsetsControllerCompat(window, decorView)` con `BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE`.

### 🟡 H-19 — Media3 1.2.1 desactualizado
- **Dónde:** `app/build.gradle:57-61`
- **Qué:** hay varias versiones nuevas con fixes HLS. Sugerido: 1.4.1 (estable) o 1.5.x.
- **Corrección:** bump + prueba de humo de reproducción.

### 🟡 H-20 — Recursos menores
- Banner TV solo en `mipmap-xhdpi` (Android TV lo escala), falta `android:roundIcon`, iconos en un solo launcher style. Sin impacto funcional.

### 🟡 H-21 — Sin indicador visual de favoritos en la lista
- `Prefs.isFavorite()` existe pero la UI no muestra estrella/badge en `item_channel.xml`; el usuario no sabe qué canales ya son favoritos salvo visitando la pestaña.

### 🟡 H-22 — CI no usa el wrapper
- `build-apk.yml:30` usa `gradle` del sistema (por eso no detecta H-05). Sugerido: `./gradlew assembleDebug` + `--scan` y subir también APK de release firmado (fase 2 del proyecto).

---

## 6. Aspectos positivos destacados

1. **Parser M3U sobresaliente**: 17/17 casos borde correctos, tolerante a basura, sin crashes, rendimiento sobrado (0,28 s para 50k canales en el port de referencia).
2. **Caché atómica** (`playlist.tmp` + rename) — una descarga fallida nunca destruye la lista vigente.
3. **Decodificación de texto pragmática**: BOM + fallback Latin-1 verificado con 1.199 nombres con acentos de la lista real.
4. **Reconexión acotada** (1 reintento, sin bucles infinitos) — decisión correcta para TV Box.
5. **Ciclo de vida cuidado en MainActivity** (recreación del player en `onStart`, release en `onStop`, `removeCallbacksAndMessages`).
6. **Manifest correcto para TV** (LEANBACK_LAUNCHER + LAUNCHER, banner, landscape, cleartext justificado).
7. **CI automático de APK** sin requerir herramientas locales.
8. **Privacidad razonable**: solo INTERNET + ACCESS_NETWORK_STATE, sin analytics.

---

## 7. Cobertura y riesgos residuales

| Riesgo | Estado |
|---|---|
| Compilación local (JDK/SDK) | ⚠️ No verificable en este equipo (sin JDK/SDK). CI es la única validación actual |
| Pruebas en dispositivo/emulador | ❌ No ejecutadas (no había dispositivo). Recomendado: humo manual con la checklist del §8 |
| Streams cifrados con DRM (Widevine) | ❌ No soportados ni probados (fuera de alcance v1) |
| Listas con autenticación HTTP (usuario/clave en URL) | ⚠️ Funciona por URL pero no hay gestor de credenciales |

## 8. Checklist de prueba en TV Box (para próxima sesión con dispositivo)

1. Instalar APK debug → primera ejecución → pantalla Setup aparece.
2. Importar lista por URL válida / inválida / sin internet → mensajes correctos.
3. Importar archivo local (UTF-8, Latin-1, UTF-16) → acentos correctos.
4. Recorrer 30 canales con foco → verificar **audio del preview** (H-04) y parpadeos (H-13).
5. Abrir canal → HOME → volver → verificar pantalla negra (H-01).
6. Marcar favorito en canal duplicado (ej. Willow Sports) → verificar que marca varios (H-02).
7. Búsqueda → abrir resultado → ARRIBA/ABAJO → verificar que recorre los resultados (H-07).
8. Volver del reproductor → verificar scroll perdido (H-06).
9. Botón ↻ con internet apagado → verificar que conserva la lista (caché atómica OK esperado).
10. ATRÁS dos veces → salir.

---

## 9. Anexo — Archivos generados por este testeo

```
testeo/
├── README.md                  ← índice de la carpeta
├── INFORME_TESTEO.md          ← este informe
├── MEJORAS.md                 ← plan priorizado de correcciones con código
└── pruebas/
    ├── harness_parser.py      ← banco de pruebas (port del parser + 24 casos)
    ├── analisis_lista_real.py ← análisis de la lista embebida con el parser
    ├── hallazgos.csv          ← catálogo machine-readable de hallazgos
    └── resultados/
        ├── resultados_parser.json / .md
        └── analisis_lista_real.json / .md
```
