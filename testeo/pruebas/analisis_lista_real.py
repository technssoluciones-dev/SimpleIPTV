# -*- coding: utf-8 -*-
"""
Análisis de la lista M3U real embebida en el APK (assets/lista_integrada.m3u)
usando el port fiel del parser de SimpleIPTV (harness_parser.py).

Produce evidencia de cómo se comportará la app con este dato real:
conteos, colisiones de stableKey (favoritos/recientes), duplicados de URL,
grupos duplicados por mayúsculas/espacios (pestañas repetidas), etc.
"""
import json
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness_parser import parse, decode_text, normalize  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]  # SimpleIPTV/
LISTA = ROOT / "app" / "src" / "main" / "assets" / "lista_integrada.m3u"
OUT = Path(__file__).resolve().parent / "resultados"
OUT.mkdir(exist_ok=True)

EXT_CONOCIDOS = (".m3u8", ".m3u", ".mpd", ".mp4", ".ts")


def main():
    raw = LISTA.read_bytes()
    t0 = time.perf_counter()
    text = decode_text(raw)
    t_dec = time.perf_counter() - t0

    t0 = time.perf_counter()
    r = parse(text)
    t_parse = time.perf_counter() - t0

    chs = r.channels
    n = len(chs)

    # --- colisiones de stableKey (favoritos/recientes comparten clave)
    key_counts = Counter(c.stable_key for c in chs)
    colisiones = {k: v for k, v in key_counts.items() if v > 1}
    canales_afectados = sum(v for v in colisiones.values())
    ejemplos = []
    for k in list(colisiones)[:8]:
        ej = [c for c in chs if c.stable_key == k][:3]
        ejemplos.append(dict(key=k, variantes=[f"{c.name} -> {c.url[:60]}…" if len(c.url) > 60 else c.name + " -> " + c.url for c in ej]))

    # --- colisiones solo entre canales con tvg-id (peor caso: favorito marca varios)
    col_id = {k: v for k, v in colisiones.items() if k.startswith("id:")}
    col_nombre = {k: v for k, v in colisiones.items() if k.startswith("n:")}

    # --- URLs duplicadas exactas
    url_counts = Counter(c.url for c in chs)
    urls_duplicadas = {u: v for u, v in url_counts.items() if v > 1}

    # --- esquemas
    esquemas = Counter(c.url.split("://", 1)[0].lower() for c in chs)

    # --- canales sin logo
    sin_logo = sum(1 for c in chs if not c.logo)

    # --- URLs sin extensión conocida (mime indetectable, depende de sniffing del servidor)
    sin_ext = sum(1 for c in chs if not c.url.split("?", 1)[0].lower().endswith(EXT_CONOCIDOS))

    # --- grupos duplicados al ignorar mayúsculas/espacios (pestañas repetidas en UI)
    grupos = r.groups
    canon = Counter(normalize(g) for g in grupos)
    grupos_duplicados = {k: v for k, v in canon.items() if v > 1}
    ejemplos_grupos = []
    for k in list(grupos_duplicados)[:8]:
        variantes = [g for g in grupos if normalize(g) == k]
        ejemplos_grupos.append(dict(canonical=k, variantes=variantes))

    # --- nombres con caracteres especiales (prueba de acentos)
    con_acentos = sum(1 for c in chs if any(ord(ch2) > 127 for ch2 in c.name))

    # --- top grupos
    top_grupos = Counter(c.group for c in chs).most_common(10)

    resumen = {
        "archivo": str(LISTA),
        "bytes": len(raw),
        "decode_segundos": round(t_dec, 4),
        "parse_segundos": round(t_parse, 4),
        "lineas_totales": r.total_lines,
        "canales": n,
        "grupos": len(grupos),
        "lineas_descartadas": r.skipped,
        "colisiones_stablekey": {
            "claves_duplicadas": len(colisiones),
            "canales_afectados": canales_afectados,
            "porcentaje": round(100 * canales_afectados / n, 1) if n else 0,
            "con_tvgid": len(col_id),
            "solo_nombre_grupo": len(col_nombre),
            "ejemplos": ejemplos,
        },
        "urls_duplicadas_exactas": {
            "total": len(urls_duplicadas),
            "canales_extra": sum(v - 1 for v in urls_duplicadas.values()),
        },
        "esquemas": dict(esquemas),
        "sin_logo": sin_logo,
        "con_caracteres_no_ascii": con_acentos,
        "urls_sin_extension_conocida": sin_ext,
        "grupos_duplicados_ui": {
            "total": len(grupos_duplicados),
            "ejemplos": ejemplos_grupos,
        },
        "top_grupos": [{"grupo": g, "canales": c} for g, c in top_grupos],
    }

    (OUT / "analisis_lista_real.json").write_text(
        json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8")

    md = ["# Resultados: análisis de la lista real embebida (assets/lista_integrada.m3u)", ""]
    md.append("| Métrica | Valor |")
    md.append("|---|---|")
    md.append(f"| Tamaño del archivo | {len(raw):,} bytes |")
    md.append(f"| Líneas procesadas | {r.total_lines:,} |")
    md.append(f"| Canales parseados | **{n:,}** |")
    md.append(f"| Grupos (pestañas) | {len(grupos)} |")
    md.append(f"| Líneas descartadas (skipped) | {r.skipped} |")
    md.append(f"| Tiempo de parseo (Python de referencia) | {t_parse*1000:.0f} ms |")
    md.append("")
    md.append("## Colisiones de stableKey (impactan favoritos/recientes)")
    md.append(f"- Claves duplicadas: **{len(colisiones)}** ({len(col_id)} por tvg-id, {len(col_nombre)} por nombre+grupo)")
    md.append(f"- Canales que comparten clave con otro: **{canales_afectados} de {n}** "
              f"({resumen['colisiones_stablekey']['porcentaje']}%)")
    md.append("- Consecuencia: marcar favorito/reciente en un canal afecta a todos los que comparten clave; "
              "el reproductor salta al primero que coincida (canal equivocado).")
    md.append("")
    md.append("Ejemplos:")
    for e in ejemplos:
        md.append(f"- `{e['key']}` → " + " | ".join(e["variantes"]))
    md.append("")
    md.append("## URLs duplicadas")
    md.append(f"- URLs idénticas repetidas: **{len(urls_duplicadas)}** (canales extra: {sum(v-1 for v in urls_duplicadas.values())})")
    md.append("")
    md.append("## Esquemas de URL")
    for s, c2 in esquemas.most_common():
        md.append(f"- {s}:// : {c2}")
    md.append("")
    md.append(f"## Otros\n- Sin logo: {sin_logo} ({round(100*sin_logo/n,1)}%)\n"
              f"- Con acentos/Unicode en el nombre: {con_acentos}\n"
              f"- URLs sin extensión conocida (HLS/DASH indefinido): {sin_ext}")
    md.append("")
    md.append("## Grupos duplicados en la UI (mayúsculas/espacios distintos)")
    md.append(f"- Pares de pestañas duplicadas: **{len(grupos_duplicados)}**")
    for e in ejemplos_grupos:
        md.append(f"- `{e['canonical']}` → " + " | ".join(repr(v) for v in e["variantes"]))
    (OUT / "analisis_lista_real.md").write_text("\n".join(md), encoding="utf-8")

    print(f"canales={n} grupos={len(grupos)} skipped={r.skipped} "
          f"colisiones={len(colisiones)} (id={len(col_id)}, nombre={len(col_nombre)}) "
          f"canales_afectados={canales_afectados} urls_dup={len(urls_duplicadas)} "
          f"grupos_dup_ui={len(grupos_duplicados)} parse={t_parse*1000:.0f}ms")


if __name__ == "__main__":
    main()
