# Análisis de la lista M3U — replica la lógica del parser Kotlin de la app
import re
import sys
import io
from collections import Counter

PATH = r"C:\Users\Hans\Downloads\lista_unificada_actualizada.m3u"

def decode(bytes_):
    if bytes_.startswith(b"\xef\xbb\xbf"):
        return bytes_[3:].decode("utf-8", "replace")
    if bytes_.startswith(b"\xff\xfe"):
        return bytes_[2:].decode("utf-16-le", "replace")
    if bytes_.startswith(b"\xfe\xff"):
        return bytes_[2:].decode("utf-16-be", "replace")
    t = bytes_.decode("utf-8", "replace")
    if t.count("\ufffd") > len(bytes_) / 200:
        return bytes_.decode("latin-1", "replace")
    return t

ATTR = re.compile(r'([\w-]+)\s*=\s*"([^"]*)"')

text = decode(open(PATH, "rb").read())
lines = text.splitlines()

channels = []
groups = Counter()
schemes = Counter()
skipped = 0
extinf = 0
pending_name = None
pending_attrs = {}

for raw in lines:
    line = raw.strip()
    if not line:
        continue
    if line.upper().startswith("#EXTINF"):
        extinf += 1
        pending_attrs = {k.lower(): v.strip() for k, v in ATTR.findall(line)}
        lq = line.rfind('"')
        ci = line.find(",", lq) if lq >= 0 else line.find(",")
        name = line[ci + 1:].strip() if ci >= 0 else ""
        if not name:
            name = pending_attrs.get("tvg-name", "")
        pending_name = name
    elif line.startswith("#"):
        continue
    else:
        low = line.lower()
        if low.startswith(("http://", "https://", "rtsp://")):
            scheme = low.split("://")[0]
            schemes[scheme] += 1
            name = pending_name or pending_attrs.get("tvg-name") or "Canal"
            group = pending_attrs.get("group-title") or "Otros"
            channels.append({
                "name": name, "url": line, "group": group,
                "logo": pending_attrs.get("tvg-logo", ""),
                "tvgId": pending_attrs.get("tvg-id", "")
            })
            groups[group] += 1
            pending_name = None
            pending_attrs = {}
        else:
            skipped += 1
            pending_name = None
            pending_attrs = {}

urls = [c["url"] for c in channels]
names_norm = [re.sub(r"[^a-z0-9]+", " ", c["name"].lower()).strip() for c in channels]
dup_urls = {u: n for u, n in Counter(urls).items() if n > 1}
dup_names = {k: v for k, v in Counter(names_norm).items() if v > 1}
same_name_multi_url = sum(1 for v in Counter(names_norm).values() if v > 1)

no_logo = sum(1 for c in channels if not c["logo"])
no_tvgid = sum(1 for c in channels if not c["tvgId"])
no_group = groups.get("Otros", 0)

print(f"EXTINF declarados      : {extinf}")
print(f"Canales reproducibles  : {len(channels)}")
print(f"Líneas inválidas       : {skipped}")
print(f"Esquemas               : {dict(schemes)}")
print(f"Grupos (categorías)    : {len(groups)}")
print(f"Sin logo               : {no_logo}")
print(f"Sin tvg-id             : {no_tvgid}")
print(f"Sin grupo -> Otros     : {no_group}")
print(f"URLs duplicadas        : {sum(v for v in dup_urls.values())} en {len(dup_urls)} URLs")
print(f"Nombres repetidos      : {same_name_multi_url} nombres con varias URLs")
print()
print("=== TOP 30 GRUPOS ===")
for g, n in groups.most_common(30):
    print(f"  {n:4d}  {g}")
print()
print(f"… y {max(0, len(groups)-30)} grupos más con menos canales")
print()
print("=== MUESTRA DE NOMBRES CON COMAS (verificación parser) ===")
shown = 0
for c in channels:
    if "," in c["name"] and shown < 5:
        print(f"  [{c['group']}] {c['name']}")
        shown += 1
if shown == 0:
    print("  (ninguno)")
