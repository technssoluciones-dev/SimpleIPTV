# Análisis y cambios — 3 de diciembre de 2026

Objetivo: que el reproductor pueda **cambiar de canal** con el mando y que los
**favoritos** funcionen bien (marcar, ver y abrir la pestaña FAVORITOS), además
de poder ver la app en vivo en un emulador.

## Lo que ya estaba bien

- `PlayerActivity` ya cambiaba de canal con ARRIBA/ABAJO y CH+/CH−.
- La lista permitía marcar favoritos con OK largo y existían las pestañas
  FAVORITOS y RECIENTES.
- El parser M3U y la caché atómica están bien resueltos y soportan listas grandes.

## Problemas encontrados

| # | Problema | Efecto |
|---|---|---|
| 1 | `stableKey` usaba solo `tvg-id`/nombre | Cientos de canales compartían clave: un favorito podía abrir otro canal. |
| 2 | No se indicaba visualmente qué canales eran favoritos. | El usuario no sabía si el OK largo había funcionado. |
| 3 | En el reproductor no se podía marcar/desmarcar favorito. | Había que volver a la lista. |
| 4 | Abrir un canal desde una búsqueda usaba la categoría anterior. | Si la clave no estaba en esa categoría, se reproducía el canal 0. |
| 5 | Al volver de segundo plano el player se liberaba y no se recreaba. | Pantalla negra tras HOME. |
| 6 | El preview de la lista no se silenciaba. | Sonido duplicado. |
| 7 | Al volver del reproductor se perdía el scroll y el canal resaltado. | Difícil continuar donde estaba. |
| 8 | Si se quitaba el último favorito estando en FAVORITOS, quedaba una pestaña vacía. | Estado inconsistente. |
| 9 | Mantener OK en el reproductor alternaba el overlay en cada repetición. | Parpadeo del overlay. |

## Cambios aplicados

- **Clave estable única** (`model/Channel.kt`): se añade el hash de la URL a la
  clave. Favoritos y recientes ya no colisionan entre canales repetidos.
- **Estrella en la lista** (`res/layout/item_channel.xml`, `ui/Adapters.kt`):
  cada canal favorito muestra una estrella.
- **Favorito desde el reproductor** (`ui/PlayerActivity.kt`):
  - OK largo agrega/quita el canal actual de favoritos.
  - El overlay muestra ★ cuando el canal es favorito.
  - Se recrea el reproductor al volver de segundo plano.
- **Cola de reproducción exacta** (`data/ChannelRepository.kt` +
  `ui/MainActivity.kt`): el reproductor recibe exactamente la lista visible
  (búsqueda, favoritos, recientes o categoría), no otra categoría.
- **Atajo MENÚ** en la lista: marca/desmarca el canal enfocado como favorito.
- **Preview silenciado** y **scroll/canal resaltado restaurados** al volver.
- **Pestaña FAVORITOS coherente** al quitar el último favorito.
- **Reintentos cancelados** al cambiar de canal.
- **CH+ / CH− del mando** avanzan/retroceden de canal (antes iban al revés).
- **Plural del encabezado**: "1 canal" en vez de "1 canales".
- **Pestañas sin canales**: FAVORITOS/RECIENTES solo aparecen si tienen
  canales presentes en la lista actual (si la lista cambia, no quedan vacías).

## Cómo probarlo

1. Instalar `apk/SimpleIPTV-1.1.0-debug.apk`.
2. En la lista, mantener OK sobre un canal → aparece ⭐ y el toast.
3. Ir a la pestaña FAVORITOS → debe contener ese canal.
4. Abrir el canal → en el reproductor, ARRIBA/ABAJO cambia de canal.
5. OK largo dentro del reproductor → agrega/quita el favorito (★ en el overlay).
6. Volver con ATRÁS → la lista queda en el mismo canal, resaltado.
7. Probar HOME y volver → el video se reanuda (antes quedaba negro).

## Ver la app en vivo

`tools/liveview.js` sirve una página con la captura del emulador (~1 s) y
botones de mando:

```powershell
node tools/liveview.js
# abrir http://127.0.0.1:7777
```

Requiere `adb` en el PATH o la variable `ADB` apuntando a `adb.exe`.

### Emulador de prueba

- AVD `SimpleIPTV_TV` (Android TV 34, x86) con `-gpu host` (SwiftShader dejaba
  la imagen congelada y `screencap` devolvía frames viejos).
- Resolución de trabajo 1280x720 para que la captura en vivo sea fluida.
- Los 3 primeros canales de la lista de prueba son streams públicos que sí
  emiten (Big Buck Bunny, Tears of Steel, Apple BipBop); el resto es la lista
  integrada real, donde muchos enlaces ya están caídos y la app muestra
  "Señal no disponible".
