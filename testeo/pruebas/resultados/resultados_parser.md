# Resultados: banco de pruebas del parser M3U

- Suite parser: **17/17** casos OK
- Suite normalize: **4/4** OK
- Suite decodeText: **2/3** OK
- Rendimiento 50k canales: **0.283 s** (176535 canales/s en Python de referencia)

| Caso | Descripción | Resultado | Detalle |
|---|---|---|---|
| basico | #EXTINF simple con nombre | ✅ OK | — |
| nombre_con_comas | Nombre con comas tras atributos | ✅ OK | — |
| atributo_con_comas | Atributo con comas en el valor | ✅ OK | — |
| sin_extinf | URL sin #EXTINF previo -> nombre deducido de la URL | ✅ OK | — |
| rtsp | rtsp:// es reproducible | ✅ OK | — |
| rtmp_no_soportado | rtmp:// se descarta y resetea el EXTINF pendiente | ✅ OK | — |
| linea_basura | Línea basura se descarta y RESETÉA el EXTINF pendiente (el nombre no se arrastra) | ✅ OK | — |
| directivas_ignoradas | #EXTVLCOPT / #KODIPROP / #EXTGRP se ignoran | ✅ OK | — |
| sin_grupo | Canal sin group-title -> Otros | ✅ OK | — |
| nombre_vacio_fallback_tvgname | EXTINF sin nombre -> usa tvg-name | ✅ OK | — |
| nombre_vacio_fallback_url | EXTINF sin nombre ni tvg-name -> deduce de URL | ✅ OK | — |
| crlf | Saltos CRLF | ✅ OK | — |
| mayusculas_extinf | #EXTINF en mayúsculas/minúsculas mixtas | ✅ OK | — |
| comillas_simples | Atributos con comillas simples (no estándar): se pierden atributos | ✅ OK | — |
| duplicados_mismo_grupo | Dos canales idénticos en nombre+grupo -> misma stableKey (colisión) | ✅ OK | — |
| colision_tvgid | Dos canales con el mismo tvg-id -> misma stableKey (colisión real de la lista) | ✅ OK | — |
| grupos_case_sensitive | Grupos que difieren solo en mayúsculas -> DOS pestañas distintas (duplicado visual) | ✅ OK | — |

### normalize()
| Entrada | Esperado | Real | Estado |
|---|---|---|---|
| `CANAL ÁÉ-ÍO` | `canal ae io` | `canal ae io` | ✅ |
| `  Fox   Sports HD+ ` | `fox sports hd` | `fox sports hd` | ✅ |
| `Ñandú TV` | `nandu tv` | `nandu tv` | ✅ |
| `Cine.Max` | `cine max` | `cine max` | ✅ |

### decodeText()
| Caso | Estado | Detalle |
|---|---|---|
| BOM UTF-8 | ✅ OK | 'http://s/a.m3u8' |
| Latin-1 sin BOM (fallback) | ✅ OK | '#EXTINF:-1,Cañón' |
| UTF-16LE sin BOM | ⚠️ LIMITACION | UTF-16LE sin BOM: nombres rotos -> '#\x00E\x00X\x00T\x00I\x00N\x00F\x00:\x00-\x001\x00,\x00N\x00i\x00ñ\x00o\x00 \x00T\x00V\x00' (documentado como limitación) |