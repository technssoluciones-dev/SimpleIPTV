# Genera los íconos, banner de TV y mockup de SimpleIPTV
# Uso: python tools/gen_assets.py
import os
from PIL import Image, ImageDraw, ImageOps, ImageFont

RES = os.path.join(os.path.dirname(__file__), "..", "app", "src", "main", "res")
DOCS = os.path.join(os.path.dirname(__file__), "..", "docs")

RED_TOP = (196, 24, 34)
RED_BOT = (90, 8, 14)
GOLD = (255, 193, 7)
WHITE = (255, 255, 255)


def font(size, bold=True):
    names = ["arialbd.ttf", "arial.ttf"] if bold else ["arial.ttf", "arialbd.ttf"]
    for n in names:
        try:
            return ImageFont.truetype("C:/Windows/Fonts/" + n, size)
        except Exception:
            continue
    return ImageFont.load_default()


def vgrad(size, top, bottom):
    g = Image.linear_gradient("L").resize(size)
    return ImageOps.colorize(g, black=top, white=bottom).convert("RGBA")


def make_icon(size):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    grad = vgrad((size, size), RED_TOP, RED_BOT)
    mask = Image.new("L", (size, size), 0)
    dm = ImageDraw.Draw(mask)
    dm.rounded_rectangle([0, 0, size - 1, size - 1], radius=int(size * 0.22), fill=255)
    img.paste(grad, (0, 0), mask)
    d = ImageDraw.Draw(img)
    cx, cy, r = size * 0.55, size * 0.5, size * 0.30
    d.polygon([(cx - r * 0.55, cy - r * 0.75), (cx - r * 0.55, cy + r * 0.75), (cx + r * 0.85, cy)],
              fill=WHITE + (255,))
    return img


def make_banner(w=320, h=180):
    img = vgrad((w, h), RED_TOP, RED_BOT)
    d = ImageDraw.Draw(img)
    # triángulo dorado
    cx, cy, r = w * 0.5, h * 0.34, 26
    d.polygon([(cx - r * 0.6, cy - r * 0.7), (cx - r * 0.6, cy + r * 0.7), (cx + r * 0.9, cy)],
              fill=GOLD)
    f1 = font(30)
    d.text((w / 2, h * 0.68), "SIMPLE IPTV", font=f1, fill=WHITE, anchor="mm")
    return img


def pill(draw, xy, radius, fill, outline=None, width=1):
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def make_mockup(path):
    W, H = 1280, 720
    img = vgrad((W, H), RED_TOP, RED_BOT)
    d = ImageDraw.Draw(img)

    # ---- barra superior ----
    d.text((28, 14), "SIMPLE IPTV", font=font(26), fill=GOLD)
    tabs = ["TODOS", "FAVORITOS", "DEPORTES", "NOTICIAS", "PELICULAS", "INFANTIL"]
    x = 240
    for i, t in enumerate(tabs):
        wbox = d.textlength(t, font=font(16)) + 32
        sel = (i == 0)
        pill(d, [x, 10, x + wbox, 46], 8,
             fill=(64, 64, 64, 160) if sel else (0, 0, 0, 0),
             outline=(255, 255, 255) if sel else None, width=3 if sel else 1)
        d.text((x + 16, 28), t, font=font(16), fill=WHITE if sel else (217, 217, 217), anchor="lm")
        x += wbox + 8

    # iconos derecha (buscar / actualizar)
    d.ellipse([W - 96, 12, W - 60, 48], outline=WHITE, width=2)
    d.line([W - 68, 42, W - 56, 54], fill=WHITE, width=3)
    d.arc([W - 52, 12, W - 20, 44], 300, 210, fill=WHITE, width=3)

    # ---- panel izquierdo ----
    px, pw = 16, int(W * 0.34)
    d.text((px + 12, 72), "TODOS · 4.700 canales", font=font(17), fill=WHITE)
    channels = [
        ("F", (16, 92, 219), "Fox Sports HD+"),
        ("E", (214, 22, 22), "ESPN HD"),
        ("H", (51, 51, 51), "HBO 2 HD"),
        ("N", (0, 90, 156), "NBA Premium"),
        ("V", (0, 150, 136), "ViVaTV HD+"),
        ("FT", (240, 90, 34), "Fashion TV"),
        ("C", (123, 31, 162), "CNN Español"),
        ("D", (2, 119, 189), "Discovery Kids"),
        ("T", (183, 28, 28), "TNT Sports HD"),
        ("A", (46, 125, 50), "Animal Planet"),
    ]
    y = 104
    ih = 54
    for i, (letter, color, name) in enumerate(channels):
        sel = (i == 0)
        pill(d, [px, y, px + pw, y + ih], 10,
             fill=(64, 64, 64, 160) if sel else (0, 0, 0, 60),
             outline=WHITE if sel else None, width=3 if sel else 0)
        # logo
        lx, ly = px + 10, y + 9
        pill(d, [lx, ly, lx + 56, ly + 36], 6, fill=color)
        d.text((lx + 28, ly + 18), letter, font=font(15), fill=WHITE, anchor="mm")
        d.text((lx + 70, y + ih / 2), name, font=font(16), fill=WHITE, anchor="lm")
        y += ih + 5

    # ---- reproductor (derecha) ----
    rx = px + pw + 12
    ry = 64
    rw = W - rx - 16
    rh = H - ry - 56
    video = vgrad((rw, rh), (25, 35, 60), (8, 10, 18))
    img.paste(video, (rx, ry))
    d = ImageDraw.Draw(img)
    d.ellipse([rx + rw / 2 - 44, ry + rh / 2 - 44, rx + rw / 2 + 44, ry + rh / 2 + 44],
              fill=(0, 0, 0, 120))
    cx, cy, r = rx + rw / 2 + 6, ry + rh / 2, 26
    d.polygon([(cx - r * 0.55, cy - r * 0.75), (cx - r * 0.55, cy + r * 0.75), (cx + r * 0.85, cy)],
              fill=GOLD)
    d.text((rx + rw / 2, ry + rh / 2 + 78), "Vista previa del canal enfocado",
           font=font(15), fill=(200, 200, 200), anchor="mm")

    # ---- barra de información ----
    d.rectangle([rx, H - 52, W - 16, H - 8], fill=(0, 0, 0, 217))
    d.text((rx + 14, H - 30), "Fox Sports HD+", font=font(18), fill=GOLD, anchor="lm")
    d.text((W - 30, H - 30), "Deportes · 1/4700", font=font(15), fill=(217, 217, 217), anchor="rm")

    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.convert("RGB").save(path, quality=95)
    print("mockup ->", path)


def main():
    mips = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}
    for dpi, size in mips.items():
        folder = os.path.join(RES, f"mipmap-{dpi}")
        os.makedirs(folder, exist_ok=True)
        make_icon(size).save(os.path.join(folder, "ic_launcher.png"))
        print("icon", dpi, size)
    folder = os.path.join(RES, "mipmap-xhdpi")
    os.makedirs(folder, exist_ok=True)
    make_banner().save(os.path.join(folder, "tv_banner.png"))
    print("banner ok")
    make_mockup(os.path.join(DOCS, "mockup_interfaz.png"))


if __name__ == "__main__":
    main()
