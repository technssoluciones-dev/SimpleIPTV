package com.simpleiptv.player.parser

import com.simpleiptv.player.model.Channel

data class ParseResult(
    val channels: List<Channel>,
    val groups: List<String>,
    val totalLines: Int,
    val skipped: Int
)

/**
 * Analizador M3U tolerante a fallos:
 * - Interpreta #EXTM3U, #EXTINF y atributos (tvg-id, tvg-name, tvg-logo, group-title…).
 * - Ignora líneas inválidas en lugar de detenerse (#EXTVLCOPT, #KODIPROP, basura, etc.).
 * - Nombres con comas y atributos con comas se manejan correctamente.
 * - Los canales sin grupo se clasifican como "Otros".
 */
object M3UParser {

    const val GROUP_OTHER = "Otros"

    private val ATTR = Regex("([\\w-]+)\\s*=\\s*\"([^\"]*)\"")

    fun parse(text: String): ParseResult {
        val channels = ArrayList<Channel>(2048)
        val groupSet = LinkedHashSet<String>()
        var skipped = 0
        var totalLines = 0

        var pendingName: String? = null
        var pendingAttrs: Map<String, String> = emptyMap()

        for (raw in text.lineSequence()) {
            val line = raw.trim()
            if (line.isEmpty()) continue
            totalLines++

            when {
                line.startsWith("#EXTINF", ignoreCase = true) -> {
                    pendingAttrs = ATTR.findAll(line)
                        .associate { it.groupValues[1].lowercase() to it.groupValues[2].trim() }
                    pendingName = extractName(line, pendingAttrs)
                }
                line.startsWith("#") -> {
                    // #EXTM3U, #EXTVLCOPT, #KODIPROP, #EXTGRP… se ignoran silenciosamente.
                }
                else -> {
                    // Línea de URL: cierra la entrada #EXTINF pendiente (si la hay).
                    if (!isPlayable(line)) {
                        pendingName = null
                        pendingAttrs = emptyMap()
                        skipped++
                        continue
                    }
                    val name = pendingName?.takeIf { it.isNotBlank() }
                        ?: pendingAttrs["tvg-name"]?.takeIf { it.isNotBlank() }
                        ?: guessNameFromUrl(line)
                    val group = pendingAttrs["group-title"]?.takeIf { it.isNotBlank() }
                        ?: GROUP_OTHER

                    channels.add(
                        Channel(
                            name = name,
                            url = line,
                            group = group,
                            logo = pendingAttrs["tvg-logo"] ?: "",
                            tvgId = pendingAttrs["tvg-id"] ?: ""
                        )
                    )
                    groupSet.add(group)
                    pendingName = null
                    pendingAttrs = emptyMap()
                }
            }
        }

        return ParseResult(
            channels = channels,
            groups = groupSet.toList().sortedWith(compareBy(String.CASE_INSENSITIVE_ORDER) { it }),
            totalLines = totalLines,
            skipped = skipped
        )
    }

    private fun isPlayable(url: String): Boolean =
        url.startsWith("http://") || url.startsWith("https://") || url.startsWith("rtsp://")

    /**
     * El nombre va después de la coma que sigue al último atributo entre comillas.
     * Soporta nombres y atributos que contienen comas: `#EXTINF:-1 group-title="A, B",Canal HD, Latino`
     */
    private fun extractName(line: String, attrs: Map<String, String>): String {
        val lastQuote = line.lastIndexOf('"')
        val commaIdx = if (lastQuote >= 0) line.indexOf(',', lastQuote) else line.indexOf(',')
        val after = if (commaIdx >= 0) line.substring(commaIdx + 1).trim() else ""
        if (after.isNotBlank()) return after
        return attrs["tvg-name"]?.trim().orEmpty()
    }

    private fun guessNameFromUrl(url: String): String {
        val clean = url.substringBefore('?').trimEnd('/')
        val last = clean.substringAfterLast('/')
        val noExt = last.substringBeforeLast('.')
        return noExt.ifBlank { "Canal" }
    }
}
