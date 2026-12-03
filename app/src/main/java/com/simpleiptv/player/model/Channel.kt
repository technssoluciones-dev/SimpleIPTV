package com.simpleiptv.player.model

import java.text.Normalizer
import java.util.Locale

/**
 * Un canal de la lista M3U.
 *
 * [stableKey] identifica al canal de forma estable entre actualizaciones de la lista:
 * usa tvg-id cuando existe; si no, un resumen normalizado de nombre + grupo.
 * Esto permite conservar favoritos y recientes aunque cambie la URL.
 */
data class Channel(
    val name: String,
    val url: String,
    val group: String,
    val logo: String = "",
    val tvgId: String = ""
) {
    val stableKey: String = run {
        // La URL entra en la clave para que dos canales con el mismo tvg-id
        // (habitual en listas IPTV) no compartan favorito/reciente.
        val urlPart = Integer.toHexString(url.hashCode())
        val id = tvgId.trim()
        if (id.isNotBlank()) "id:$id@$urlPart"
        else "n:${normalize(name)}|g:${normalize(group)}@$urlPart"
    }

    companion object {
        /** Minúsculas sin acentos ni símbolos, para búsquedas y claves. */
        fun normalize(s: String): String {
            val n = Normalizer.normalize(s.lowercase(Locale.ROOT), Normalizer.Form.NFD)
            return n.replace(Regex("\\p{M}+"), "")
                .replace(Regex("[^a-z0-9]+"), " ")
                .trim()
        }
    }
}

/** Pestañas especiales que no provienen del group-title de la lista. */
object Categories {
    const val ALL = "TODOS"
    const val FAV = "FAVORITOS"
    const val REC = "RECIENTES"
}
