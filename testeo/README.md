# Carpeta de Testeo — SimpleIPTV

Resultado del testeo profesional del proyecto (2026-11-26).

## Contenido

| Archivo | Descripción |
|---|---|
| [INFORME_TESTEO.md](INFORME_TESTEO.md) | **Informe completo**: resumen ejecutivo, metodología, resultados del banco de pruebas, análisis de la lista real, catálogo de 22 hallazgos con severidad y ubicación exacta, aspectos positivos y checklist de prueba en TV Box. |
| [MEJORAS.md](MEJORAS.md) | **Plan de mejoras priorizado** (P0→P3) con snippets de código listos para aplicar a cada hallazgo. |
| [pruebas/hallazgos.csv](pruebas/hallazgos.csv) | Catálogo machine-readable de los 22 hallazgos (id, severidad, archivo, línea, mejora asociada). |
| [pruebas/harness_parser.py](pruebas/harness_parser.py) | Banco de pruebas: port fiel del parser Kotlin + 24 casos (parser, normalize, decodeText, rendimiento). |
| [pruebas/analisis_lista_real.py](pruebas/analisis_lista_real.py) | Análisis de la lista embebida en el APK con el mismo parser (colisiones, duplicados, grupos). |
| [pruebas/resultados/](pruebas/resultados/) | Resultados crudos en JSON y Markdown de ambas suites. |

## Resumen en 30 segundos

- **Parser M3U: excelente** — 17/17 casos borde OK; 4.704 canales reales en 54 ms.
- **3 bugs críticos**: pantalla negra al volver de segundo plano (PlayerActivity), favoritos/recientes rotos por claves duplicadas (5% de los canales de la lista), y contradicción README↔APK (lista de terceros embebida).
- **UX**: preview con audio audible, scroll perdido al volver del reproductor, búsqueda no sincronizada con el reproductor.
- **Proyecto**: 0 tests automatizados, lint desactivado, `gradlew` roto (falta wrapper jar), Media3 desactualizado.
- **Plan de mejoras**: P0 ≈ 1 día (M1–M5) deja la app estable; P1 ≈ 2 días la deja lista para publicar.

## Cómo reproducir las pruebas

```powershell
python testeo\pruebas\harness_parser.py        # casos borde + rendimiento
python testeo\pruebas\analisis_lista_real.py   # análisis de la lista embebida
```
(Requiere Python 3.10+; los resultados se regeneran en `pruebas/resultados/`.)
