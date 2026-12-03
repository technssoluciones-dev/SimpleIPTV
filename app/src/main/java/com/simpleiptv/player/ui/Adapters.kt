package com.simpleiptv.player.ui

import android.graphics.Typeface
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import android.widget.ImageView
import android.widget.TextView
import androidx.recyclerview.widget.RecyclerView
import androidx.core.view.isVisible
import coil.load
import com.simpleiptv.player.R
import com.simpleiptv.player.data.Prefs
import com.simpleiptv.player.model.Channel

/**
 * Lista de canales (panel izquierdo). Optimizada para listas de miles de entradas:
 * RecyclerView recicla vistas y los logotipos se cargan en diferido con caché (Coil).
 */
class ChannelAdapter(
    private val onClick: (Channel) -> Unit,
    private val onFocus: (Channel) -> Unit,
    private val onLongPress: (Channel) -> Unit
) : RecyclerView.Adapter<ChannelAdapter.ChannelViewHolder>() {

    private val items = mutableListOf<Channel>()
    private var selectedKey: String? = null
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

    fun setSelected(key: String?) {
        selectedKey = key
        notifyDataSetChanged()
    }

    class ChannelViewHolder(view: View) : RecyclerView.ViewHolder(view) {
        val logo: ImageView = view.findViewById(R.id.ivLogo)
        val name: TextView = view.findViewById(R.id.tvName)
        val favorite: ImageView = view.findViewById(R.id.ivFavorite)
    }

    override fun onCreateViewHolder(parent: ViewGroup, viewType: Int): ChannelViewHolder {
        val view = LayoutInflater.from(parent.context)
            .inflate(R.layout.item_channel, parent, false)
        return ChannelViewHolder(view)
    }

    override fun getItemCount(): Int = items.size

    override fun onBindViewHolder(holder: ChannelViewHolder, position: Int) {
        val channel = items[position]
        holder.name.text = if (channel.stableKey in favKeys) "★ ${channel.name}" else channel.name
        holder.name.setTypeface(
            null,
            if (channel.stableKey == selectedKey) Typeface.BOLD else Typeface.NORMAL
        )
        holder.favorite.isVisible = Prefs.isFavorite(channel.stableKey)

        if (channel.logo.isNotBlank()) {
            holder.logo.load(channel.logo) {
                crossfade(120)
                placeholder(R.drawable.logo_placeholder)
                error(R.drawable.logo_placeholder)
            }
        } else {
            holder.logo.setImageResource(R.drawable.logo_placeholder)
        }

        holder.itemView.setOnClickListener { onClick(channel) }
        holder.itemView.setOnLongClickListener { onLongPress(channel); true }
        holder.itemView.setOnFocusChangeListener { _, hasFocus -> if (hasFocus) onFocus(channel) }
    }
}

/** Pestañas superiores de categorías (TODOS, FAVORITOS, grupos de la lista…). */
class CategoryAdapter(
    private val onSelect: (String) -> Unit
) : RecyclerView.Adapter<CategoryAdapter.TabViewHolder>() {

    private val items = mutableListOf<String>()
    private var selected: String? = null

    fun submit(list: List<String>, selected: String?) {
        items.clear()
        items.addAll(list)
        this.selected = selected
        notifyDataSetChanged()
    }

    class TabViewHolder(view: View) : RecyclerView.ViewHolder(view) {
        val text: TextView = view.findViewById(R.id.tvTab)
    }

    override fun onCreateViewHolder(parent: ViewGroup, viewType: Int): TabViewHolder {
        val view = LayoutInflater.from(parent.context)
            .inflate(R.layout.item_category, parent, false)
        return TabViewHolder(view)
    }

    override fun getItemCount(): Int = items.size

    override fun onBindViewHolder(holder: TabViewHolder, position: Int) {
        val category = items[position]
        holder.text.text = category
        holder.itemView.isSelected = (category == selected)
        holder.itemView.setOnClickListener { onSelect(category) }
    }
}
