package com.simpleiptv.player.data

import android.content.Context
import android.content.SharedPreferences
import org.json.JSONArray

/**
 * Preferencias locales del usuario (nunca de la lista): favoritos, recientes,
 * último canal visto y fuente de la lista. Se conservan al actualizar la lista.
 */
object Prefs {

    private const val FILE = "simple_iptv_prefs"

    private lateinit var sp: SharedPreferences

    fun init(context: Context) {
        if (!this::sp.isInitialized) {
            sp = context.getSharedPreferences(FILE, Context.MODE_PRIVATE)
        }
    }

    var sourceUrl: String
        get() = sp.getString("source_url", "") ?: ""
        set(v) = sp.edit().putString("source_url", v).apply()

    /** URI content:// de un archivo local importado (persistente entre reinicios). */
    var sourceUri: String
        get() = sp.getString("source_uri", "") ?: ""
        set(v) = sp.edit().putString("source_uri", v).apply()

    var sourceName: String
        get() = sp.getString("source_name", "") ?: ""
        set(v) = sp.edit().putString("source_name", v).apply()

    var lastChannelKey: String
        get() = sp.getString("last_channel", "") ?: ""
        set(v) = sp.edit().putString("last_channel", v).apply()

    var lastCategory: String
        get() = sp.getString("last_category", "") ?: ""
        set(v) = sp.edit().putString("last_category", v).apply()

    val hasSource: Boolean
        get() = sourceUrl.isNotBlank() || sourceUri.isNotBlank()

    // ------------------- Favoritos -------------------

    fun favorites(): MutableList<String> = jsonArrayToList("favorites")

    fun isFavorite(key: String): Boolean = favorites().contains(key)

    /** Alterna favorito y devuelve true si quedó agregado. */
    fun toggleFavorite(key: String): Boolean {
        val list = favorites()
        val added = if (list.contains(key)) {
            list.remove(key); false
        } else {
            list.add(key); true
        }
        saveList("favorites", list)
        return added
    }

    // ------------------- Recientes -------------------

    fun recents(): MutableList<String> = jsonArrayToList("recents")

    fun pushRecent(key: String) {
        val list = recents()
        list.remove(key)
        list.add(0, key)
        while (list.size > 20) list.removeAt(list.size - 1)
        saveList("recents", list)
    }

    // ------------------- Almacenamiento JSON -------------------

    private fun jsonArrayToList(name: String): MutableList<String> {
        val raw = sp.getString(name, "[]") ?: "[]"
        return try {
            val arr = JSONArray(raw)
            (0 until arr.length()).map { arr.optString(it) }.toMutableList()
        } catch (_: Exception) {
            mutableListOf()
        }
    }

    private fun saveList(name: String, list: List<String>) {
        val arr = JSONArray()
        list.forEach { arr.put(it) }
        sp.edit().putString(name, arr.toString()).apply()
    }
}
