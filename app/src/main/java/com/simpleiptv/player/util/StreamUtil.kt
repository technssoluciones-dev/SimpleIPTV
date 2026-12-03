package com.simpleiptv.player.util

import androidx.media3.common.MediaItem
import androidx.media3.common.MimeTypes

object StreamUtil {

    /**
     * Construye el MediaItem indicando el MIME type cuando la URL lo permite.
     * Esto evita fallos de detección en servidores que no envían Content-Type correcto.
     */
    fun buildMediaItem(url: String): MediaItem {
        val builder = MediaItem.Builder().setUri(url)
        val clean = url.substringBefore('?').lowercase()
        when {
            clean.endsWith(".m3u8") || clean.endsWith(".m3u") -> builder.setMimeType(MimeTypes.APPLICATION_M3U8)
            clean.endsWith(".mpd") -> builder.setMimeType(MimeTypes.APPLICATION_MPD)
            clean.endsWith(".mp4") -> builder.setMimeType(MimeTypes.VIDEO_MP4)
        }
        return builder.build()
    }

    /**
     * Decodifica los bytes de una lista detectando BOM (UTF-8 / UTF-16) y
     * recurriendo a Latin-1 cuando UTF-8 produce demasiados caracteres inválidos
     * (listas antiguas con acentos codificados en ISO-8859-1).
     */
    fun decodeText(bytes: ByteArray): String {
        if (bytes.size >= 3 &&
            bytes[0] == 0xEF.toByte() && bytes[1] == 0xBB.toByte() && bytes[2] == 0xBF.toByte()
        ) return String(bytes, 3, bytes.size - 3, Charsets.UTF_8)

        if (bytes.size >= 2 && bytes[0] == 0xFF.toByte() && bytes[1] == 0xFE.toByte())
            return String(bytes, 2, bytes.size - 2, Charsets.UTF_16LE)

        if (bytes.size >= 2 && bytes[0] == 0xFE.toByte() && bytes[1] == 0xFF.toByte())
            return String(bytes, 2, bytes.size - 2, Charsets.UTF_16BE)

        val utf8 = String(bytes, Charsets.UTF_8)
        val invalid = utf8.count { it == '\uFFFD' }
        return if (bytes.isNotEmpty() && invalid > bytes.size / 200)
            String(bytes, Charsets.ISO_8859_1)
        else
            utf8
    }
}
