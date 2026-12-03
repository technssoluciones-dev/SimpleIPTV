# Resultados: análisis de la lista real embebida (assets/lista_integrada.m3u)

| Métrica | Valor |
|---|---|
| Tamaño del archivo | 1,121,072 bytes |
| Líneas procesadas | 9,611 |
| Canales parseados | **4,704** |
| Grupos (pestañas) | 145 |
| Líneas descartadas (skipped) | 9 |
| Tiempo de parseo (Python de referencia) | 54 ms |

## Colisiones de stableKey (impactan favoritos/recientes)
- Claves duplicadas: **100** (95 por tvg-id, 5 por nombre+grupo)
- Canales que comparten clave con otro: **236 de 4704** (5.0%)
- Consecuencia: marcar favorito/reciente en un canal afecta a todos los que comparten clave; el reproductor salta al primero que coincida (canal equivocado).

Ejemplos:
- `id:WillowSports.us` → Willow Sports -> https://amg01269-amg01269c1-firetv-us-5377.playouts.now.amag… | Willow Sports -> https://amg01269-amg01269c1-sportstribal-emea-5204.playouts.… | Willow Sports -> https://amg01269-amg01269c1-distrotv-us-5379.playouts.now.am…
- `id:CricketGold.au@SD` → Cricket Gold (1080p) -> https://streams2.sofast.tv/ptnr-yupptv/title-cricketgold/v1/… | Cricket Gold -> https://d1nj4u39ja4cn0.cloudfront.net/v1/master/9d062541f2ff… | Cricket Gold -> https://d382r3rgbxdixq.cloudfront.net/scheduler/scheduleMast…
- `id:PTVSports.pk` → PTV Sports HD -> http://filex.me:8080/live/03098001921RDB/03098001921RDB/2471… | PTV Sports -> http://103.135.253.32:8080/PTV-SPORTS/tracks-v1a1/mono.m3u8 | PTV Sports -> https://tvsen5.aynaott.com/kP9vX2mZ7qL5wN3t/index.m3u8
- `id:ASports.sports` → A Sports -> http://filex.me:8080/live/03098001921RDB/03098001921RDB/2471… | CricBuzz -> http://rgkkw.live/live/1Aoen7elp5/IgMJ60tmAa/2494.ts
- `id:StrongmanChampionsLeague.uk` → Strongman Champions League -> https://cb4748b76e2c4b11bb5790666256964b.mediatailor.us-east… | Strongman Champions League -> https://rightsboosterltd-scl-1-nl.samsung.wurl.tv/playlist.m… | Strongman Champions League -> https://rightsboosterltd-scl-1-dk.samsung.wurl.tv/playlist.m…
- `id:FIFAPlus.uk` → FIFA+ -> https://ba3e2e93.wurl.com/master/f36d25e7e52f1ba8d7e56eb859c… | FIFA+ -> https://jmp2.uk/plu-660bfc4424e1d000085b5f93.m3u8 | FIFA+ -> https://jmp2.uk/plu-660bfcd07bcd860008796ae8.m3u8
- `id:FIFAPlus.uk@English` → FIFA+ (720p) -> https://jmp2.uk/plu-660c29b5aec9680008f5b4a4.m3u8 | FIFA+ (1080p) -> https://95cedebd.wurl.com/master/f36d25e7e52f1ba8d7e56eb859c…
- `id:TOPBarca.pl` → TOP Barca (1080p) -> https://amg17560-fcb-amg17560c1-rakuten-uk-4891.playouts.now… | TOP Barca (1080p) -> https://amg17560-fcb-amg17560c1-rakuten-uk-4891.playouts.now…

## URLs duplicadas
- URLs idénticas repetidas: **98** (canales extra: 102)

## Esquemas de URL
- https:// : 3405
- http:// : 1298
- rtsp:// : 1

## Otros
- Sin logo: 211 (4.5%)
- Con acentos/Unicode en el nombre: 1199
- URLs sin extensión conocida (HLS/DASH indefinido): 427

## Grupos duplicados en la UI (mayúsculas/espacios distintos)
- Pares de pestañas duplicadas: **2**
- `mexico` → 'Mexico' | 'México'
- `peru` → 'Peru' | 'Perú'