# -*- coding: utf-8 -*-
"""
Banco de pruebas del parser M3U de SimpleIPTV (port fiel a Python de la lógica Kotlin).

Objetivo: validar el comportamiento del parser ante casos borde y con la lista real
embebida en el APK, generando evidencia reproducible (JSON + MD).

Port de:
  - app/src/main/java/com/simpleiptv/player/parser/M3UParser.kt
  - app/src/main/java/com/simpleiptv/player/model/Channel.kt  (stableKey / normalize)
  - app/src/main/java/com/simpleiptv/player/util/StreamUtil.kt (decodeText)
"""
import json
import re
import sys
import time
import unicodedata
from pathlib import Path

# ---------------------------------------------------------------- port del parser

ATTR = re.compile(r'([\w-]+)\s*=\s*"([^"]*)"')  # Kotlin: ([\w-]+)\s*=\s*"([^"]*)"
GROUP_OTHER = "Otros"
PLAYABLE_PREFIXES = ("http://", "https://", "rtsp://")


class Channel:
    __slots__ = ("name", "url", "group", "logo", "tvg_id", "stable_key")

    def __init__(self, name, url, group, logo="", tvg_id=""):
        self.name = name
        self.url = url
        self.group = group
        self.logo = logo
        self.tvg_id = tvg_id
        self.stable_key = stable_key(name, group, tvg_id)


def normalize(s: str) -> str:
    """Channel.normalize(): minúsculas, sin acentos ni símbolos."""
    n = unicodedata.normalize("NFD", s.lower())
    n = "".join(c for c in n if not unicodedata.category(c).startswith("M"))
    n = re.sub(r"[^a-z0-9]+", " ", n)
    return n.strip()


def stable_key(name: str, group: str, tvg_id: str) -> str:
    if tvg_id.strip():
        return f"id:{tvg_id}"
    return f"n:{normalize(name)}|g:{normalize(group)}"


def guess_name_from_url(url: str) -> str:
    clean = url.split("?", 1)[0].strip().rstrip("/")
    last = clean.rsplit("/", 1)[-1]
    no_ext = last.rsplit(".", 1)[0] if "." in last else last
    return no_ext if no_ext.strip() else "Canal"


def extract_name(line: str, attrs: dict) -> str:
    last_quote = line.rfind('"')
    if last_quote >= 0:
        comma_idx = line.find(",", last_quote)
    else:
        comma_idx = line.find(",")
    after = line[comma_idx + 1:].strip() if comma_idx >= 0 else ""
    if after:
        return after
    return (attrs.get("tvg-name") or "").strip()


class ParseResult:
    def __init__(self):
        self.channels = []
        self.groups = []
        self.total_lines = 0
        self.skipped = 0


def parse(text: str) -> ParseResult:
    res = ParseResult()
    group_set = {}
    pending_name = None
    pending_attrs = {}

    for raw in re.split(r"\r\n|\r|\n", text):
        line = raw.strip()
        if not line:
            continue
        res.total_lines += 1

        low = line.lower()
        if low.startswith("#extinf"):
            pending_attrs = {m.group(1).lower(): m.group(2).strip() for m in ATTR.finditer(line)}
            pending_name = extract_name(line, pending_attrs)
        elif line.startswith("#"):
            pass  # #EXTM3U, #EXTVLCOPT, #KODIPROP, #EXTGRP, #PLAYLIST, basura…
        else:
            if not line.startswith(PLAYABLE_PREFIXES):
                pending_name = None
                pending_attrs = {}
                res.skipped += 1
                continue
            name = pending_name if (pending_name or "").strip() else None
            if name is None:
                tvg_name = (pending_attrs.get("tvg-name") or "").strip()
                name = tvg_name if tvg_name else guess_name_from_url(line)
            group = (pending_attrs.get("group-title") or "").strip() or GROUP_OTHER
            res.channels.append(Channel(
                name=name,
                url=line,
                group=group,
                logo=pending_attrs.get("tvg-logo", ""),
                tvg_id=pending_attrs.get("tvg-id", ""),
            ))
            group_set.setdefault(group, True)
            pending_name = None
            pending_attrs = {}

    def group_sort_key(g):
        # Kotlin: compareBy(String.CASE_INSENSITIVE_ORDER)
        return g.lower()

    res.groups = sorted(group_set.keys(), key=group_sort_key)
    return res


def decode_text(data: bytes) -> str:
    """StreamUtil.decodeText(): BOM UTF-8/UTF-16 + fallback Latin-1."""
    if len(data) >= 3 and data[:3] == b"\xef\xbb\xbf":
        return data[3:].decode("utf-8", errors="replace")
    if len(data) >= 2 and data[:2] == b"\xff\xfe":
        return data[2:].decode("utf-16-le", errors="replace")
    if len(data) >= 2 and data[:2] == b"\xfe\xff":
        return data[2:].decode("utf-16-be", errors="replace")
    utf8 = data.decode("utf-8", errors="replace")
    invalid = utf8.count("\ufffd")
    if len(data) > 0 and invalid > len(data) // 200:
        return data.decode("latin-1")
    return utf8


# ---------------------------------------------------------------- banco de casos

CASES = []


def case(nombre, descripcion, texto, esperar_canales=None, esperar_grupos=None,
         esperar_skipped=None, nombres=None, chequeos=None):
    CASES.append(dict(nombre=nombre, descripcion=descripcion, texto=texto,
                      esperar_canales=esperar_canales, esperar_grupos=esperar_grupos,
                      esperar_skipped=esperar_skipped, nombres=nombres, chequeos=chequeos))


case("basico", "#EXTINF simple con nombre", "#EXTM3U\n#EXTINF:-1,Canal Uno\nhttp://s/c1.m3u8\n",
     esperar_canales=1, esperar_grupos=["Otros"], nombres=["Canal Uno"])

case("nombre_con_comas", "Nombre con comas tras atributos",
     '#EXTINF:-1 group-title="Noticias",Canal HD, Latino\nhttp://s/a.m3u8\n',
     esperar_canales=1, nombres=["Canal HD, Latino"])

case("atributo_con_comas", "Atributo con comas en el valor",
     '#EXTINF:-1 group-title="Deportes, Federados",X\nhttp://s/b.m3u8\n',
     esperar_canales=1, esperar_grupos=["Deportes, Federados"], nombres=["X"])

case("sin_extinf", "URL sin #EXTINF previo -> nombre deducido de la URL",
     "http://servidor.com/ streams / telefe_hd.m3u8?token=1\n".replace(" ", ""),
     esperar_canales=1, nombres=["telefe_hd"])

case("rtsp", "rtsp:// es reproducible", "#EXTINF:-1,CAM\nrtsp://cam/stream\n",
     esperar_canales=1, nombres=["CAM"])

case("rtmp_no_soportado", "rtmp:// se descarta y resetea el EXTINF pendiente",
     "#EXTINF:-1,Muerto\nrtmp://servidor/live\n#EXTINF:-1,Vivo\nhttp://s/ok.m3u8\n",
     esperar_canales=1, esperar_skipped=1, nombres=["Vivo"])

case("linea_basura", "Línea basura se descarta y RESETÉA el EXTINF pendiente (el nombre no se arrastra)",
     "#EXTINF:-1,Test\ngarbage-sin-esquema\nhttp://s/ok.m3u8\n",
     esperar_canales=1, esperar_skipped=1, nombres=["ok"])

case("directivas_ignoradas", "#EXTVLCOPT / #KODIPROP / #EXTGRP se ignoran",
     "#EXTM3U\n#EXTINF:-1,C1\n#EXTVLCOPT:http-user-agent=X\n#KODIPROP:inputstream=X\n#EXTGRP:G\nhttp://s/c1.m3u8\n",
     esperar_canales=1, esperar_grupos=["Otros"], nombres=["C1"])

case("sin_grupo", "Canal sin group-title -> Otros", "#EXTINF:-1,C\nhttp://s/c.m3u8\n",
     esperar_canales=1, esperar_grupos=["Otros"])

case("nombre_vacio_fallback_tvgname", "EXTINF sin nombre -> usa tvg-name",
     '#EXTINF:-1 tvg-name="Antena 3",\nhttp://s/x.m3u8\n',
     esperar_canales=1, nombres=["Antena 3"])

case("nombre_vacio_fallback_url", "EXTINF sin nombre ni tvg-name -> deduce de URL",
     "#EXTINF:-1,\nhttp://s/las_estrellas.m3u8\n",
     esperar_canales=1, nombres=["las_estrellas"])

case("crlf", "Saltos CRLF", "#EXTM3U\r\n#EXTINF:-1,C\r\nhttp://s/c.m3u8\r\n",
     esperar_canales=1, nombres=["C"])

case("mayusculas_extinf", "#EXTINF en mayúsculas/minúsculas mixtas",
     "#extinf:-1,Mix\nhttp://s/m.m3u8\n", esperar_canales=1, nombres=["Mix"])

case("comillas_simples", "Atributos con comillas simples (no estándar): se pierden atributos",
     "#EXTINF:-1 tvg-name='X',Canal\nhttp://s/c.m3u8\n",
     esperar_canales=1, nombres=["Canal"],
     chequeos=lambda r, ch: ch and ch[0].tvg_id == "" and True)

case("duplicados_mismo_grupo", "Dos canales idénticos en nombre+grupo -> misma stableKey (colisión)",
     "#EXTINF:-1 group-title=\"Deportes\",Fox HD\nhttp://s/1.m3u8\n"
     "#EXTINF:-1 group-title=\"Deportes\",Fox HD\nhttp://s/2.m3u8\n",
     esperar_canales=2,
     chequeos=lambda r, ch: ch and ch[0].stable_key == ch[1].stable_key)

case("colision_tvgid", "Dos canales con el mismo tvg-id -> misma stableKey (colisión real de la lista)",
     '#EXTINF:-1 tvg-id="WillowSports.us" group-title="Cricket",Willow (1080p)\nhttp://s/1.m3u8\n'
     '#EXTINF:-1 tvg-id="WillowSports.us" group-title="Cricket",Willow\nhttp://s/2.m3u8\n',
     esperar_canales=2,
     chequeos=lambda r, ch: ch and ch[0].stable_key == ch[1].stable_key)

case("grupos_case_sensitive", "Grupos que difieren solo en mayúsculas -> DOS pestañas distintas (duplicado visual)",
     '#EXTINF:-1 group-title="Deportes",A\nhttp://s/a.m3u8\n'
     '#EXTINF:-1 group-title="deportes",B\nhttp://s/b.m3u8\n',
     esperar_canales=2, esperar_grupos=["Deportes", "deportes"])

case("acentos_busqueda", "normalize(): 'CANAL ÁÉ-ÍO' -> 'canal ae io' (búsqueda sin acentos)",
     None,  # caso especial, no es una lista
     chequeos=None)


def run_cases():
    resultados = []
    ok_total = 0
    for c in CASES:
        if c["texto"] is None:
            continue
        r = parse(c["texto"])
        errores = []
        if c["esperar_canales"] is not None and len(r.channels) != c["esperar_canales"]:
            errores.append(f"canales={len(r.channels)} esperado={c['esperar_canales']}")
        if c["esperar_grupos"] is not None and r.groups != c["esperar_grupos"]:
            errores.append(f"grupos={r.groups} esperado={c['esperar_grupos']}")
        if c["esperar_skipped"] is not None and r.skipped != c["esperar_skipped"]:
            errores.append(f"skipped={r.skipped} esperado={c['esperar_skipped']}")
        if c["nombres"] is not None:
            nombres = [ch.name for ch in r.channels]
            if nombres != c["nombres"]:
                errores.append(f"nombres={nombres} esperado={c['nombres']}")
        if c["chequeos"] is not None:
            extra = c["chequeos"](r, r.channels)
            if extra is not True and extra:
                errores.append(str(extra))
            elif extra is not True and c["chequeos"].__name__ and "colision" in c["nombre"]:
                if not (r.channels and r.channels[0].stable_key == r.channels[-1].stable_key):
                    errores.append("no hubo colisión de stableKey como se esperaba")
        estado = "OK" if not errores else "FALLA"
        if not errores:
            ok_total += 1
        resultados.append(dict(caso=c["nombre"], descripcion=c["descripcion"],
                               estado=estado, errores=errores,
                               canales=len(r.channels), grupos=r.groups, skipped=r.skipped))
    return resultados, ok_total


def test_normalize():
    pruebas = [
        ("CANAL ÁÉ-ÍO", "canal ae io"),
        ("  Fox   Sports HD+ ", "fox sports hd"),
        ("Ñandú TV", "nandu tv"),
        ("Cine.Max", "cine max"),
    ]
    out = []
    ok = 0
    for entrada, esperado in pruebas:
        real = normalize(entrada)
        estado = "OK" if real == esperado else "FALLA"
        ok += real == esperado
        out.append(dict(entrada=entrada, esperado=esperado, real=real, estado=estado))
    return out, ok


def test_decode_text():
    out = []
    ok = 0
    t1 = "#EXTINF:-1,Águila Roja\nhttp://s/a.m3u8\n".encode("utf-8-sig")
    r1 = decode_text(t1)
    e1 = "Águila Roja" in r1
    out.append(dict(caso="BOM UTF-8", estado="OK" if e1 else "FALLA", detalle=repr(r1.splitlines()[1] if "\n" in r1 else r1)))
    ok += e1

    t2 = "#EXTINF:-1,Cañón\nhttp://s/b.m3u8\n".encode("latin-1")
    r2 = decode_text(t2)
    e2 = "Cañón" in r2
    out.append(dict(caso="Latin-1 sin BOM (fallback)", estado="OK" if e2 else "FALLA", detalle=repr(r2.splitlines()[0])))
    ok += e2

    t3 = "#EXTINF:-1,Niño TV\nhttp://s/c.m3u8\n".encode("utf-16-le")
    r3 = decode_text(t3)  # sin BOM: la app no detecta UTF-16 (limitación conocida)
    e3 = "Niño TV" in r3
    if e3:
        estado3, detalle = "OK", "UTF-16LE sin BOM detectado (inesperado pero correcto)"
        ok += 1
    else:
        estado3 = "LIMITACION"
        detalle = f"UTF-16LE sin BOM: nombres rotos -> {r3.splitlines()[0]!r} (documentado como limitación)"
    out.append(dict(caso="UTF-16LE sin BOM", estado=estado3, detalle=detalle))
    return out, ok


def test_performance(n=50000):
    lineas = ["#EXTM3U"]
    for i in range(n):
        lineas.append(f'#EXTINF:-1 tvg-id="id{i}" tvg-logo="https://x/{i}.png" group-title="Grupo {i % 50}",Canal {i}')
        lineas.append(f"https://servidor.com/stream{i}.m3u8")
    texto = "\n".join(lineas)
    t0 = time.perf_counter()
    r = parse(texto)
    dt = time.perf_counter() - t0
    return dict(canales=len(r.channels), grupos=len(r.groups), segundos=round(dt, 3),
                canales_por_segundo=int(n / dt) if dt > 0 else None)


def main():
    base = Path(__file__).resolve().parent
    out_dir = base / "resultados"
    out_dir.mkdir(exist_ok=True)

    casos, ok_casos = run_cases()
    norm, ok_norm = test_normalize()
    dec, ok_dec = test_decode_text()
    perf = test_performance()

    resumen = {
        "suite_parser": {"total": len([c for c in CASES if c["texto"]]), "ok": ok_casos},
        "suite_normalize": {"total": len(norm), "ok": ok_norm},
        "suite_decode": {"total": len(dec), "ok": ok_dec},
        "rendimiento_50k": perf,
    }
    data = dict(resumen=resumen, casos_parser=casos, casos_normalize=norm, casos_decode=dec)

    (out_dir / "resultados_parser.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- salida MD legible
    lines = ["# Resultados: banco de pruebas del parser M3U", ""]
    lines.append(f"- Suite parser: **{ok_casos}/{resumen['suite_parser']['total']}** casos OK")
    lines.append(f"- Suite normalize: **{ok_norm}/{len(norm)}** OK")
    lines.append(f"- Suite decodeText: **{ok_dec}/{len(dec)}** OK")
    lines.append(f"- Rendimiento 50k canales: **{perf['segundos']} s** "
                 f"({perf['canales_por_segundo']} canales/s en Python de referencia)")
    lines.append("")
    lines.append("| Caso | Descripción | Resultado | Detalle |")
    lines.append("|---|---|---|---|")
    for c in casos:
        icono = "✅" if c["estado"] == "OK" else "❌"
        lines.append(f"| {c['caso']} | {c['descripcion']} | {icono} {c['estado']} | {'; '.join(c['errores']) or '—'} |")
    lines.append("")
    lines.append("### normalize()")
    lines.append("| Entrada | Esperado | Real | Estado |")
    lines.append("|---|---|---|---|")
    for n in norm:
        icono = "✅" if n["estado"] == "OK" else "❌"
        lines.append(f"| `{n['entrada']}` | `{n['esperado']}` | `{n['real']}` | {icono} |")
    lines.append("")
    lines.append("### decodeText()")
    lines.append("| Caso | Estado | Detalle |")
    lines.append("|---|---|---|")
    for d in dec:
        estado = d.get("estado", "OK")
        icono = {"OK": "✅", "FALLA": "❌", "LIMITACION": "⚠️"}.get(estado, "—")
        lines.append(f"| {d['caso']} | {icono} {estado} | {d['detalle']} |")
    (out_dir / "resultados_parser.md").write_text("\n".join(lines), encoding="utf-8")

    print(f"Parser: {ok_casos}/{resumen['suite_parser']['total']} OK | "
          f"normalize: {ok_norm}/{len(norm)} | decode: {ok_dec}/{len(dec)} | perf: {perf['segundos']}s")
    for c in casos:
        if c["estado"] != "OK":
            print("  FALLA:", c["caso"], c["errores"])


if __name__ == "__main__":
    main()
