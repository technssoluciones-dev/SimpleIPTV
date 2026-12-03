#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
aplicar_cambios.py - Agrega a SimpleIPTV controles táctiles en el reproductor
(anterior/siguiente, lista de canales, aspecto, favorito, gestos) y estrella
de favorito en la lista de canales.

Uso (desde la raíz del repo o indicando la ruta):
    python aplicar_cambios.py                      # repo = carpeta actual
    python aplicar_cambios.py C:\ruta\SimpleIPTV
    python aplicar_cambios.py --dry-run            # solo verifica, no escribe
    python aplicar_cambios.py --branch             # crea la rama feature/controles-favoritos

Es seguro ejecutarlo más de una vez: lo que ya está aplicado se omite.
Si algún punto de anclaje no coincide, aborta SIN modificar nada.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

PKG = "app/src/main/java/com/simpleiptv/player"
RES = "app/src/main/res"
BRANCH = "feature/controles-favoritos"


class Fallo(Exception):
    pass


class Doc:
    """Archivo de texto en memoria. Normaliza a \\n y conserva el estilo original (CRLF/LF)."""

    def __init__(self, path: Path):
        if not path.exists():
            raise Fallo(f"No existe {path}. Ejecuta el script desde la raíz de SimpleIPTV.")
        raw = path.read_bytes().decode("utf-8")
        self.path = path
        self.crlf = "\r\n" in raw
        self.text = raw.replace("\r\n", "\n")
        self.original = self.text

    @property
    def changed(self) -> bool:
        return self.text != self.original

    def save(self):
        out = self.text.replace("\n", "\r\n") if self.crlf else self.text
        self.path.write_bytes(out.encode("utf-8"))


ERRORES = []


def _contexto(doc: Doc, pista: str, radio: int = 4) -> str:
    lineas = doc.text.split("\n")
    for i, l in enumerate(lineas):
        if pista in l:
            ini, fin = max(0, i - radio), min(len(lineas), i + radio + 1)
            return "\n".join(f"        | {x}" for x in lineas[ini:fin])
    return f"        (no aparece '{pista}' en el archivo)"


def _fallar(doc: Doc, nombre: str, n: int, pista):
    msg = f"{doc.path.name}: no pude aplicar '{nombre}' ({n} coincidencias, se esperaba 1)."
    if pista:
        msg += f"\n      Así se ve tu archivo cerca de '{pista}':\n" + _contexto(doc, pista)
    ERRORES.append(msg)


def reemplazar(doc: Doc, old: str, new: str, nombre: str, report: list, pista=None):
    """Reemplaza `old` por `new` exactamente una vez. Si `new` ya está, lo omite."""
    if new in doc.text:
        report.append(("=", doc.path.name, nombre + " (ya aplicado)"))
        return
    n = doc.text.count(old)
    if n != 1:
        _fallar(doc, nombre, n, pista)
        return
    doc.text = doc.text.replace(old, new)
    report.append(("+", doc.path.name, nombre))


def reemplazar_re(doc: Doc, patron: str, new: str, nombre: str, report: list, pista=None):
    """Igual que reemplazar(), pero `patron` es una expresión regular tolerante a espacios."""
    if new in doc.text:
        report.append(("=", doc.path.name, nombre + " (ya aplicado)"))
        return
    coincidencias = list(re.finditer(patron, doc.text))
    if len(coincidencias) != 1:
        _fallar(doc, nombre, len(coincidencias), pista)
        return
    m = coincidencias[0]
    doc.text = doc.text[:m.start()] + new + doc.text[m.end():]
    report.append(("+", doc.path.name, nombre))


# ----------------------------------------------------------------------------
# Contenido nuevo
# ----------------------------------------------------------------------------

CONTROLS_XML = """
    <!-- Controles táctiles: anterior / lista / favorito / aspecto / siguiente -->
    <LinearLayout
        android:id="@+id/controls"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:layout_gravity="bottom"
        android:background="@drawable/bg_overlay"
        android:gravity="center"
        android:orientation="horizontal"
        android:padding="12dp">

        <ImageButton
            android:id="@+id/btnPrev"
            android:layout_width="56dp"
            android:layout_height="56dp"
            android:background="?attr/selectableItemBackgroundBorderless"
            android:contentDescription="Anterior"
            android:src="@drawable/ic_prev" />

        <TextView
            android:id="@+id/btnList"
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:layout_marginStart="24dp"
            android:padding="12dp"
            android:text="Canales"
            android:textColor="@android:color/white"
            android:textSize="16sp" />

        <ImageButton
            android:id="@+id/btnFav"
            android:layout_width="56dp"
            android:layout_height="56dp"
            android:layout_marginStart="24dp"
            android:background="?attr/selectableItemBackgroundBorderless"
            android:contentDescription="Favorito"
            android:src="@drawable/ic_star_off" />

        <TextView
            android:id="@+id/btnAspect"
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:layout_marginStart="24dp"
            android:padding="12dp"
            android:text="Aspecto"
            android:textColor="@android:color/white"
            android:textSize="16sp" />

        <ImageButton
            android:id="@+id/btnNext"
            android:layout_width="56dp"
            android:layout_height="56dp"
            android:layout_marginStart="24dp"
            android:background="?attr/selectableItemBackgroundBorderless"
            android:contentDescription="Siguiente"
            android:src="@drawable/ic_next" />
    </LinearLayout>
"""

# nombre -> (color, pathData)
DRAWABLES = {
    "ic_star_on": (
        "#FFC107",
        "M12,17.27L18.18,21l-1.64,-7.03L22,9.24l-7.19,-0.61L12,2 9.19,8.63 2,9.24l5.46,4.73L5.82,21z",
    ),
    "ic_star_off": (
        "#FFFFFF",
        "M22,9.24l-7.19,-0.62L12,2 9.19,8.63 2,9.24l5.46,4.73L5.82,21 12,17.27 18.18,21l-1.63,-7.03L22,9.24"
        "zM12,15.4l-3.76,2.27 1,-4.28 -3.32,-2.88 4.38,-0.38L12,6.1l1.71,4.04 4.38,0.38 -3.32,2.88 1,4.28L12,15.4z",
    ),
    "ic_prev": ("#FFFFFF", "M6,6h2v12H6zM9.5,12l8.5,6V6z"),
    "ic_next": ("#FFFFFF", "M6,18l8.5,-6L6,6v12zM16,6v12h2V6h-2z"),
}

VECTOR_TMPL = """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="32dp"
    android:height="32dp"
    android:viewportWidth="24"
    android:viewportHeight="24">
    <path
        android:fillColor="{color}"
        android:pathData="{path}" />
</vector>
"""

STRING_CHANNEL_LIST = '    <string name="channel_list">Lista de canales</string>\n'

PLAYER_PROPS = """    private lateinit var controls: View
    private lateinit var btnFav: ImageButton
    private lateinit var btnPrev: ImageButton
    private lateinit var btnNext: ImageButton
    private lateinit var btnList: View
    private lateinit var btnAspect: View
    private lateinit var gestures: GestureDetector
"""

PLAYER_BIND = """        controls = findViewById(R.id.controls)
        btnFav = findViewById(R.id.btnFav)
        btnPrev = findViewById(R.id.btnPrev)
        btnNext = findViewById(R.id.btnNext)
        btnList = findViewById(R.id.btnList)
        btnAspect = findViewById(R.id.btnAspect)
"""

PLAYER_METHODS = """    // ---------- Controles táctiles y favoritos ----------

    @SuppressLint("ClickableViewAccessibility")
    private fun setupControls() {
        btnPrev.setOnClickListener { playIndex(index - 1) }
        btnNext.setOnClickListener { playIndex(index + 1) }
        btnFav.setOnClickListener { toggleFavoriteCurrent() }
        btnAspect.setOnClickListener { cycleResizeMode(1) }
        btnList.setOnClickListener { showChannelList() }

        gestures = GestureDetector(this, object : GestureDetector.SimpleOnGestureListener() {
            override fun onDown(e: MotionEvent): Boolean = true

            override fun onSingleTapUp(e: MotionEvent): Boolean {
                toggleOverlay()
                return true
            }

            override fun onFling(
                e1: MotionEvent?, e2: MotionEvent, velocityX: Float, velocityY: Float
            ): Boolean {
                if (e1 == null) return false
                val dx = e2.x - e1.x
                val dy = e2.y - e1.y
                if (abs(dy) > abs(dx) && abs(dy) > 120) {
                    // Deslizar hacia arriba = canal siguiente; hacia abajo = anterior
                    playIndex(if (dy < 0) index + 1 else index - 1)
                    return true
                }
                return false
            }
        })
        playerView.setOnTouchListener { _, ev -> gestures.onTouchEvent(ev) }
    }

    private fun toggleFavoriteCurrent() {
        val ch = playlist.getOrNull(index) ?: return
        val added = Prefs.toggleFavorite(ch.stableKey)
        updateFavIcon()
        Toast.makeText(
            this,
            if (added) R.string.favorite_added else R.string.favorite_removed,
            Toast.LENGTH_SHORT
        ).show()
        showOverlay()
    }

    private fun updateFavIcon() {
        val ch = playlist.getOrNull(index) ?: return
        btnFav.setImageResource(
            if (Prefs.isFavorite(ch.stableKey)) R.drawable.ic_star_on else R.drawable.ic_star_off
        )
    }

    private fun showChannelList() {
        val names = playlist.mapIndexed { i, c -> "${i + 1}. ${c.name}" }.toTypedArray()
        AlertDialog.Builder(this)
            .setTitle(R.string.channel_list)
            .setSingleChoiceItems(names, index) { d, which ->
                d.dismiss()
                playIndex(which)
            }
            .show()
    }

    // OK corto = mostrar/ocultar info; OK largo = favorito
    override fun onKeyLongPress(keyCode: Int, event: KeyEvent?): Boolean {
        if (keyCode == KeyEvent.KEYCODE_DPAD_CENTER || keyCode == KeyEvent.KEYCODE_ENTER) {
            toggleFavoriteCurrent()
            return true
        }
        return super.onKeyLongPress(keyCode, event)
    }

    override fun onKeyUp(keyCode: Int, event: KeyEvent?): Boolean {
        if ((keyCode == KeyEvent.KEYCODE_DPAD_CENTER || keyCode == KeyEvent.KEYCODE_ENTER) &&
            event != null && event.isTracking && !event.isCanceled
        ) {
            toggleOverlay()
            return true
        }
        return super.onKeyUp(keyCode, event)
    }

"""

ADAPTER_SUBMIT_OLD = """    private var selectedKey: String? = null

    fun submit(list: List<Channel>) {
        items.clear()
        items.addAll(list)
        notifyDataSetChanged()
    }
"""

ADAPTER_SUBMIT_NEW = """    private var selectedKey: String? = null
    private var favKeys: Set<String> = emptySet()

    fun submit(list: List<Channel>) {
        items.clear()
        items.addAll(list)
        favKeys = Prefs.favorites().toHashSet()
        notifyDataSetChanged()
    }

    /** Recarga los favoritos y repinta la lista sin perder el foco (payload evita recrear filas). */
    fun refreshFavorites() {
        favKeys = Prefs.favorites().toHashSet()
        notifyItemRangeChanged(0, items.size, "fav")
    }
"""


# ----------------------------------------------------------------------------
# Aplicación de cambios
# ----------------------------------------------------------------------------

def refrescar_favoritos_main(doc: Doc, report: list):
    """Inserta adapter.refreshFavorites() justo después de Prefs.toggleFavorite(...) en MainActivity."""
    nombre = "refreshFavorites() al marcar favorito"
    if ".refreshFavorites()" in doc.text:
        report.append(("=", doc.path.name, nombre + " (ya aplicado)"))
        return
    # nombre real de la variable del ChannelAdapter (por defecto: channelAdapter)
    m = re.search(r"(\w+)\s*:\s*ChannelAdapter\b", doc.text) or re.search(r"(\w+)\s*=\s*ChannelAdapter\(", doc.text)
    adaptador = m.group(1) if m else "channelAdapter"
    # primera llamada a Prefs.toggleFavorite(...) (la de marcar favorito en la lista)
    llamadas = list(re.finditer(r"^([ \t]*)[^\n]*Prefs\.toggleFavorite\([^\n]*\n", doc.text, re.M))
    if len(llamadas) != 1:
        _fallar(doc, nombre, len(llamadas), "toggleFavorite")
        return
    ll = llamadas[0]
    insercion = f"{ll.group(1)}{adaptador}.refreshFavorites()\n"
    doc.text = doc.text[:ll.end()] + insercion + doc.text[ll.end():]
    report.append(("+", doc.path.name, nombre))


def preparar(repo: Path, report: list):
    docs = {}

    # --- activity_player.xml
    xml = Doc(repo / RES / "layout/activity_player.xml")
    docs["xml"] = xml
    if 'android:id="@+id/controls"' in xml.text:
        report.append(("=", xml.path.name, "bloque de controles (ya aplicado)"))
    else:
        i = xml.text.rfind("</FrameLayout>")
        if i < 0:
            raise Fallo("activity_player.xml: no encuentro </FrameLayout>.")
        xml.text = xml.text[:i] + CONTROLS_XML.lstrip("\n") + xml.text[i:]
        report.append(("+", xml.path.name, "bloque de controles"))

    # --- strings.xml
    strings = Doc(repo / RES / "values/strings.xml")
    docs["strings"] = strings
    if 'name="channel_list"' in strings.text:
        report.append(("=", strings.path.name, "string channel_list (ya aplicado)"))
    else:
        i = strings.text.rfind("</resources>")
        if i < 0:
            raise Fallo("strings.xml: no encuentro </resources>.")
        strings.text = strings.text[:i] + STRING_CHANNEL_LIST + strings.text[i:]
        report.append(("+", strings.path.name, "string channel_list"))

    # --- PlayerActivity.kt
    p = Doc(repo / PKG / "ui/PlayerActivity.kt")
    docs["player"] = p
    PISTAS = {
        "llamada a setupControls()": "bindViews()",
        "bindViews()": "findViewById(R.id.loading)",
        "updateFavIcon() en playIndex": "pushRecent",
        "métodos nuevos": "cycleResizeMode",
        "showOverlay() muestra controles": "fun showOverlay",
        "hideOverlay() oculta controles": "fun hideOverlay",
    }
    R = lambda old, new, nombre: reemplazar(p, old, new, nombre, report, PISTAS.get(nombre))

    R("import android.view.KeyEvent\n",
      "import android.view.GestureDetector\nimport android.view.KeyEvent\nimport android.view.MotionEvent\n",
      "imports de gestos")
    R("import android.widget.ProgressBar\n",
      "import android.widget.ImageButton\nimport android.widget.ProgressBar\n",
      "import ImageButton")
    R("import androidx.appcompat.app.AppCompatActivity\n",
      "import androidx.appcompat.app.AlertDialog\nimport androidx.appcompat.app.AppCompatActivity\n",
      "import AlertDialog")
    R("import com.simpleiptv.player.util.StreamUtil\n",
      "import com.simpleiptv.player.util.StreamUtil\nimport kotlin.math.abs\n",
      "import kotlin.math.abs")
    R("    private lateinit var loading: ProgressBar\n",
      "    private lateinit var loading: ProgressBar\n" + PLAYER_PROPS,
      "propiedades de vistas")
    R("        bindViews()\n        enterImmersiveMode()\n",
      "        bindViews()\n        setupControls()\n        enterImmersiveMode()\n",
      "llamada a setupControls()")
    R("        loading = findViewById(R.id.loading)\n",
      "        loading = findViewById(R.id.loading)\n" + PLAYER_BIND,
      "bindViews()")
    R("        Prefs.pushRecent(channel.stableKey)\n",
      "        Prefs.pushRecent(channel.stableKey)\n        updateFavIcon()\n",
      "updateFavIcon() en playIndex")
    reemplazar_re(
        p,
        r"([ \t]*)KeyEvent\.KEYCODE_DPAD_CENTER\s*,\s*KeyEvent\.KEYCODE_ENTER\s*->\s*\{[^{}]*?\}[ \t]*\n",
        """            KeyEvent.KEYCODE_DPAD_CENTER, KeyEvent.KEYCODE_ENTER -> {
                // Clic corto: info. Clic largo: favorito (ver onKeyUp / onKeyLongPress)
                event?.let { if (it.repeatCount == 0) it.startTracking() }
                return true
            }
""",
        "OK corto/largo en onKeyDown", report, pista="DPAD_CENTER")
    R("    private fun cycleResizeMode(direction: Int) {\n",
      PLAYER_METHODS + "    private fun cycleResizeMode(direction: Int) {\n",
      "métodos nuevos")
    R("        overlay.isVisible = true\n        handler.removeCallbacks(hideOverlayRunnable)\n",
      "        overlay.isVisible = true\n        controls.isVisible = true\n        handler.removeCallbacks(hideOverlayRunnable)\n",
      "showOverlay() muestra controles")
    R("    private fun hideOverlay() {\n        overlay.isVisible = false\n    }\n",
      "    private fun hideOverlay() {\n        overlay.isVisible = false\n        controls.isVisible = false\n    }\n",
      "hideOverlay() oculta controles")

    # --- Adapters.kt
    a = Doc(repo / PKG / "ui/Adapters.kt")
    docs["adapters"] = a
    reemplazar(a, "import com.simpleiptv.player.model.Channel\n",
               "import com.simpleiptv.player.data.Prefs\nimport com.simpleiptv.player.model.Channel\n",
               "import Prefs", report)
    reemplazar(a, ADAPTER_SUBMIT_OLD, ADAPTER_SUBMIT_NEW, "favKeys + refreshFavorites()", report)
    reemplazar(a, "        holder.name.text = channel.name\n",
               '        holder.name.text = if (channel.stableKey in favKeys) "★ ${channel.name}" else channel.name\n',
               "estrella en la lista", report)

    # --- MainActivity.kt
    m = Doc(repo / PKG / "ui/MainActivity.kt")
    docs["main"] = m
    refrescar_favoritos_main(m, report)

    # --- Íconos (archivos nuevos)
    nuevos = []
    for nombre, (color, path) in DRAWABLES.items():
        destino = repo / RES / "drawable" / f"{nombre}.xml"
        if destino.exists():
            report.append(("=", destino.name, "ícono (ya existe)"))
        else:
            nuevos.append((destino, VECTOR_TMPL.format(color=color, path=path)))
            report.append(("+", destino.name, "ícono nuevo"))

    return docs, nuevos


def main():
    ap = argparse.ArgumentParser(description="Aplica controles táctiles y favoritos a SimpleIPTV")
    ap.add_argument("repo", nargs="?", default=".", help="Ruta a la raíz del repo (por defecto: carpeta actual)")
    ap.add_argument("--dry-run", action="store_true", help="Solo verifica, no escribe nada")
    ap.add_argument("--branch", action="store_true", help=f"Crea la rama {BRANCH} antes de aplicar")
    args = ap.parse_args()

    repo = Path(args.repo).resolve()
    report = []
    try:
        docs, nuevos = preparar(repo, report)
    except Fallo as e:
        print(f"\n[ERROR] {e}\nNo se modificó ningún archivo.")
        sys.exit(1)

    if ERRORES:
        print(f"\n[ERROR] {len(ERRORES)} cambio(s) no se pudieron aplicar:\n")
        for e in ERRORES:
            print(f"  - {e}\n")
        print("No se modificó ningún archivo. Pégame este mensaje completo y ajusto el script.")
        sys.exit(1)

    print(f"\nRepo: {repo}\n")
    for marca, archivo, nombre in report:
        print(f"  [{marca}] {archivo:<22} {nombre}")

    if args.dry_run:
        print("\n(dry-run) No se escribió nada. Los anclajes coinciden.")
        return

    if args.branch:
        r = subprocess.run(["git", "-C", str(repo), "checkout", "-b", BRANCH])
        if r.returncode != 0:
            print(f"\n[ERROR] No pude crear la rama {BRANCH} (¿ya existe o hay cambios pendientes?). No se escribió nada.")
            sys.exit(1)

    escritos = 0
    for d in docs.values():
        if d.changed:
            d.save()
            escritos += 1
    for destino, contenido in nuevos:
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(contenido, encoding="utf-8", newline="\n")
        escritos += 1

    print(f"\nListo: {escritos} archivo(s) escritos." if escritos else "\nNada que hacer: todo ya estaba aplicado.")
    if escritos:
        print("Siguiente: gradlew.bat assembleDebug   (o Run en Android Studio)")


if __name__ == "__main__":
    main()