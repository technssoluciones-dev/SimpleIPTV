package com.simpleiptv.player.ui

import android.annotation.SuppressLint
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.view.KeyEvent
import android.view.View
import android.widget.EditText
import android.widget.ImageView
import android.widget.ProgressBar
import android.widget.TextView
import android.widget.Toast
import androidx.annotation.OptIn
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.core.view.isVisible
import androidx.lifecycle.lifecycleScope
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player
import androidx.media3.common.util.UnstableApi
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.ui.PlayerView
import androidx.recyclerview.widget.LinearLayoutManager
import androidx.recyclerview.widget.RecyclerView
import com.simpleiptv.player.R
import com.simpleiptv.player.data.ChannelRepository
import com.simpleiptv.player.data.Prefs
import com.simpleiptv.player.model.Categories
import com.simpleiptv.player.model.Channel
import com.simpleiptv.player.util.StreamUtil
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/**
 * Pantalla principal tipo Tele Latino:
 *  - Pestañas de categorías arriba, lista de canales a la izquierda con logos,
 *    vista previa del canal a la derecha y barra de información abajo.
 *  - Navegación 100% por control remoto (D-pad + OK + ATRÁS).
 */
@OptIn(UnstableApi::class)
class MainActivity : AppCompatActivity() {

    private lateinit var tabsRv: RecyclerView
    private lateinit var channelsRv: RecyclerView
    private lateinit var playerView: PlayerView
    private lateinit var infoName: TextView
    private lateinit var infoGroup: TextView
    private lateinit var headerTitle: TextView
    private lateinit var progress: ProgressBar
    private lateinit var btnRefresh: ImageView
    private lateinit var btnSearch: ImageView

    private lateinit var tabAdapter: CategoryAdapter
    private lateinit var channelAdapter: ChannelAdapter

    private var player: ExoPlayer? = null
    private var tabs: List<String> = listOf(Categories.ALL)
    private var selectedTab: String = Categories.ALL
    private var visibleChannels: List<Channel> = emptyList()
    private var searchQuery: String? = null
    private var previewJob: Job? = null
    private var lastPreviewChannel: Channel? = null
    private var focusedChannel: Channel? = null
    private var lastBackTime = 0L

    private val playerListener = object : Player.Listener {
        override fun onPlayerError(error: PlaybackException) {
            infoGroup.text = getString(R.string.signal_unavailable)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Prefs.init(applicationContext)

        // Si hay lista integrada en el APK o caché, abrimos directo;
        // solo la primera vez sin lista se muestra la pantalla de importación.
        if (!Prefs.hasSource && !ChannelRepository.hasIntegratedList(this)) {
            startActivity(Intent(this, SetupActivity::class.java))
            finish()
            return
        }

        setContentView(R.layout.activity_main)
        bindViews()

        tabsRv.layoutManager = LinearLayoutManager(this, LinearLayoutManager.HORIZONTAL, false)
        tabAdapter = CategoryAdapter(onSelect = { selectCategory(it) })
        tabsRv.adapter = tabAdapter

        channelsRv.layoutManager = LinearLayoutManager(this)
        channelAdapter = ChannelAdapter(
            onClick = { openPlayer(it) },
            onFocus = { onChannelFocused(it) },
            onLongPress = { toggleFavorite(it) }
        )
        channelsRv.adapter = channelAdapter

        btnRefresh.setOnClickListener { refreshList() }
        // Mantener presionado ↻ abre la pantalla para cambiar la fuente de la lista
        btnRefresh.setOnLongClickListener {
            startActivity(Intent(this, SetupActivity::class.java))
            true
        }
        btnSearch.setOnClickListener { showSearchDialog() }

        player = ExoPlayer.Builder(this).build()
        playerView.player = player
        player?.addListener(playerListener)
        player?.volume = 0f          // el preview no debe sonar
        player?.playWhenReady = true

        initialLoad()
    }

    private fun bindViews() {
        tabsRv = findViewById(R.id.tabsRv)
        channelsRv = findViewById(R.id.channelsRv)
        playerView = findViewById(R.id.previewPlayer)
        infoName = findViewById(R.id.infoName)
        infoGroup = findViewById(R.id.infoGroup)
        headerTitle = findViewById(R.id.headerTitle)
        progress = findViewById(R.id.progress)
        btnRefresh = findViewById(R.id.btnRefresh)
        btnSearch = findViewById(R.id.btnSearch)
        playerView.useController = false
    }

    private fun initialLoad() {
        progress.isVisible = true
        lifecycleScope.launch {
            if (ChannelRepository.ensureLoaded(this@MainActivity)) {
                progress.isVisible = false
                restoreState()
            } else if (Prefs.hasSource) {
                refreshList() // hay fuente configurada: descargar / leer
            } else {
                progress.isVisible = false
                startActivity(Intent(this@MainActivity, SetupActivity::class.java))
                finish()
            }
        }
    }

    private fun restoreState() {
        buildTabs()
        val saved = Prefs.lastCategory
        val start = if (tabs.contains(saved)) saved else Categories.ALL
        selectCategory(start)

        val lastKey = Prefs.lastChannelKey
        val idx = visibleChannels.indexOfFirst { it.stableKey == lastKey }
        if (idx >= 0) {
            channelAdapter.setSelected(lastKey)
            channelsRv.scrollToPosition(idx)
            focusChannelAt(idx)
        }
    }

    /** Pone el foco del mando en un canal concreto (para que ARRIBA/ABAJO funcione ya). */
    private fun focusChannelAt(position: Int) {
        if (position < 0) return
        channelsRv.post {
            val lm = channelsRv.layoutManager as? LinearLayoutManager ?: return@post
            lm.findViewByPosition(position)?.requestFocus()
        }
    }

    private fun buildTabs() {
        val list = mutableListOf(Categories.ALL)
        // Solo mostramos pestañas que tengan canales: si la lista cambió y un
        // favorito/reciente ya no existe, no debe quedar una pestaña vacía.
        if (ChannelRepository.channelsFor(Categories.FAV).isNotEmpty()) list.add(Categories.FAV)
        if (ChannelRepository.channelsFor(Categories.REC).isNotEmpty()) list.add(Categories.REC)
        list.addAll(ChannelRepository.groups())
        tabs = list
        tabAdapter.submit(list, selectedTab)
    }

    private fun selectCategory(category: String) {
        selectedTab = category
        searchQuery = null
        Prefs.lastCategory = category
        tabAdapter.submit(tabs, category)
        applyChannelList(ChannelRepository.channelsFor(category), category)
    }

    private fun applyChannelList(list: List<Channel>, title: String, keepPosition: Boolean = false) {
        val first = (channelsRv.layoutManager as? LinearLayoutManager)
            ?.findFirstVisibleItemPosition() ?: 0
        visibleChannels = list
        headerTitle.text = resources.getQuantityString(
            R.plurals.channel_list_count_plural, list.size, title, list.size
        )
        channelAdapter.submit(list)
        channelsRv.scrollToPosition(if (keepPosition) first.coerceAtLeast(0) else 0)
    }

    private fun onChannelFocused(channel: Channel) {
        focusedChannel = channel
        infoName.text = channel.name
        infoGroup.text = channel.group
        // Cambio diferido: evita abrir una conexión por cada movimiento del foco
        previewJob?.cancel()
        previewJob = lifecycleScope.launch {
            delay(700)
            playPreview(channel)
        }
    }

    private fun playPreview(channel: Channel) {
        lastPreviewChannel = channel
        val p = player ?: return
        p.setMediaItem(StreamUtil.buildMediaItem(channel.url))
        p.prepare()
        p.playWhenReady = true
    }

    private fun openPlayer(channel: Channel) {
        Prefs.lastChannelKey = channel.stableKey
        Prefs.pushRecent(channel.stableKey)
        // El reproductor recibe exactamente lo que se ve en pantalla
        // (búsqueda, favoritos, recientes o una categoría).
        ChannelRepository.playbackQueue = visibleChannels
        val intent = Intent(this, PlayerActivity::class.java)
        intent.putExtra(PlayerActivity.EXTRA_CATEGORY, selectedTab)
        intent.putExtra(PlayerActivity.EXTRA_KEY, channel.stableKey)
        startActivity(intent)
    }

    private fun toggleFavorite(channel: Channel) {
        val added = Prefs.toggleFavorite(channel.stableKey)
        channelAdapter.refreshFavorites()
        Toast.makeText(
            this,
            if (added) R.string.favorite_added else R.string.favorite_removed,
            Toast.LENGTH_SHORT
        ).show()
        buildTabs()
        when {
            selectedTab == Categories.FAV -> {
                // Si se quitó el último favorito, la pestaña deja de existir.
                selectCategory(if (Prefs.favorites().isEmpty()) Categories.ALL else Categories.FAV)
            }
            else -> channelAdapter.notifyDataSetChanged()
        }
    }

    @SuppressLint("ShowToast")
    private fun refreshList() {
        progress.isVisible = true
        lifecycleScope.launch {
            val report = when {
                Prefs.sourceUrl.isNotBlank() ->
                    ChannelRepository.loadFromUrl(this@MainActivity, Prefs.sourceUrl)
                Prefs.sourceUri.startsWith("asset:") ->
                    ChannelRepository.loadFromAssets(
                        this@MainActivity,
                        Prefs.sourceUri.removePrefix("asset:")
                    )
                Prefs.sourceUri.isNotBlank() ->
                    ChannelRepository.loadFromUri(this@MainActivity, Uri.parse(Prefs.sourceUri))
                else ->
                    com.simpleiptv.player.data.LoadReport(
                        0, 0, 0, "", false, getString(R.string.no_source)
                    )
            }

            progress.isVisible = false
            if (report.channels > 0) {
                Toast.makeText(
                    this@MainActivity,
                    getString(R.string.list_updated, report.channels, report.groups),
                    Toast.LENGTH_SHORT
                ).show()
                buildTabs()
                val start = if (tabs.contains(selectedTab)) selectedTab else Categories.ALL
                selectCategory(start)
            } else {
                Toast.makeText(
                    this@MainActivity,
                    getString(R.string.list_error, report.message),
                    Toast.LENGTH_LONG
                ).show()
                if (ChannelRepository.channels().isEmpty() && !isFinishing) {
                    startActivity(Intent(this@MainActivity, SetupActivity::class.java))
                    finish()
                }
            }
        }
    }

    private fun showSearchDialog() {
        val input = EditText(this)
        input.setSingleLine(true)
        input.hint = getString(R.string.search_hint)
        AlertDialog.Builder(this)
            .setTitle(R.string.search_title)
            .setView(input)
            .setPositiveButton(R.string.ok) { _, _ -> applySearch(input.text.toString().trim()) }
            .setNegativeButton(R.string.cancel, null)
            .show()
    }

    private fun applySearch(query: String) {
        if (query.isEmpty()) {
            selectCategory(selectedTab)
            return
        }
        searchQuery = query
        val q = Channel.normalize(query)
        val result = ChannelRepository.channels().filter {
            Channel.normalize(it.name).contains(q) ||
                Channel.normalize(it.group).contains(q) ||
                it.tvgId.contains(query, ignoreCase = true)
        }
        tabAdapter.submit(tabs, null)
        applyChannelList(result, getString(R.string.search_results))
    }

    override fun onResume() {
        super.onResume()
        // Favoritos/recientes/último canal pueden haber cambiado en el reproductor.
        if (!this::channelAdapter.isInitialized || ChannelRepository.channels().isEmpty()) return
        if (searchQuery != null) {
            applySearch(searchQuery!!)
            return
        }
        buildTabs()
        val category = if (tabs.contains(selectedTab)) selectedTab else Categories.ALL
        selectedTab = category
        tabAdapter.submit(tabs, category)
        applyChannelList(ChannelRepository.channelsFor(category), category, keepPosition = true)

        // Resaltar (y mostrar) el último canal reproducido.
        val key = Prefs.lastChannelKey
        val idx = visibleChannels.indexOfFirst { it.stableKey == key }
        if (idx >= 0) {
            channelAdapter.setSelected(key)
            channelsRv.scrollToPosition(idx)
            focusChannelAt(idx)
        }
    }

    override fun onKeyDown(keyCode: Int, event: KeyEvent?): Boolean {
        // Atajo de mando: MENÚ marca/desmarca como favorito el canal enfocado.
        if (keyCode == KeyEvent.KEYCODE_MENU) {
            focusedChannel?.let { toggleFavorite(it); return true }
        }
        return super.onKeyDown(keyCode, event)
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        when {
            searchQuery != null -> selectCategory(selectedTab) // ATRÁS limpia la búsqueda
            else -> {
                val now = System.currentTimeMillis()
                if (now - lastBackTime < 2000) {
                    finishAffinity()
                } else {
                    lastBackTime = now
                    Toast.makeText(this, R.string.back_again_exit, Toast.LENGTH_SHORT).show()
                }
            }
        }
    }

    override fun onStart() {
        super.onStart()
        if (player == null && ChannelRepository.channels().isNotEmpty()) {
            player = ExoPlayer.Builder(this).build()
            playerView.player = player
            player?.addListener(playerListener)
            player?.volume = 0f
            player?.playWhenReady = true
            // Reanudar el preview del último canal enfocado.
            lastPreviewChannel?.let { playPreview(it) }
        }
    }

    override fun onStop() {
        super.onStop()
        previewJob?.cancel()
        player?.release()
        player = null
        playerView.player = null
    }
}
