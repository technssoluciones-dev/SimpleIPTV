package com.simpleiptv.player.ui

import android.annotation.SuppressLint
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.KeyEvent
import android.view.View
import android.widget.ProgressBar
import android.widget.TextView
import android.widget.Toast
import androidx.annotation.OptIn
import androidx.appcompat.app.AppCompatActivity
import androidx.core.view.isVisible
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player
import androidx.media3.common.util.UnstableApi
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.ui.AspectRatioFrameLayout
import androidx.media3.ui.PlayerView
import com.simpleiptv.player.R
import com.simpleiptv.player.data.ChannelRepository
import com.simpleiptv.player.data.Prefs
import com.simpleiptv.player.model.Categories
import com.simpleiptv.player.model.Channel
import com.simpleiptv.player.util.StreamUtil

/**
 * Reproductor a pantalla completa.
 *
 * Control remoto:
 *  - ARRIBA / ABAJO (o CH+ / CH−): canal anterior / siguiente de la categoría.
 *  - OK: muestra/oculta la información del canal.
 *  - IZQUIERDA / DERECHA: relación de aspecto (Ajustar → Llenar → Zoom).
 *  - ATRÁS: volver a la lista.
 *
 * Reconexión controlada: 1 reintento automático; si falla se informa el error
 * y el usuario puede cambiar de canal. Nunca reintenta infinitamente.
 */
@OptIn(UnstableApi::class)
class PlayerActivity : AppCompatActivity() {

    companion object {
        const val EXTRA_CATEGORY = "category"
        const val EXTRA_KEY = "key"

        private const val OVERLAY_TIMEOUT_MS = 4000L
        private const val RETRY_DELAY_MS = 2000L
    }

    private lateinit var playerView: PlayerView
    private lateinit var overlay: View
    private lateinit var txtChannel: TextView
    private lateinit var txtInfo: TextView
    private lateinit var txtError: TextView
    private lateinit var loading: ProgressBar

    private var player: ExoPlayer? = null
    private var playlist: List<Channel> = emptyList()
    private var index = -1
    private var retries = 0

    private val handler = Handler(Looper.getMainLooper())
    private val hideOverlayRunnable = Runnable { hideOverlay() }

    private val playerListener = object : Player.Listener {
        override fun onPlaybackStateChanged(state: Int) {
            when (state) {
                Player.STATE_READY -> {
                    loading.isVisible = false
                    txtError.isVisible = false
                    showOverlay()
                }
                Player.STATE_BUFFERING -> loading.isVisible = true
                else -> {}
            }
        }

        override fun onPlayerError(error: PlaybackException) {
            handleError()
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Prefs.init(applicationContext)
        setContentView(R.layout.activity_player)
        bindViews()
        enterImmersiveMode()

        val category = intent.getStringExtra(EXTRA_CATEGORY) ?: Categories.ALL
        val key = intent.getStringExtra(EXTRA_KEY) ?: Prefs.lastChannelKey
        playlist = ChannelRepository.channelsFor(category).ifEmpty { ChannelRepository.channels() }
        index = playlist.indexOfFirst { it.stableKey == key }.let { if (it >= 0) it else 0 }

        player = ExoPlayer.Builder(this).build()
        playerView.player = player
        player?.addListener(playerListener)

        playIndex(index)
    }

    private fun bindViews() {
        playerView = findViewById(R.id.playerView)
        overlay = findViewById(R.id.overlay)
        txtChannel = findViewById(R.id.txtChannel)
        txtInfo = findViewById(R.id.txtInfo)
        txtError = findViewById(R.id.txtError)
        loading = findViewById(R.id.loading)
    }

    private fun playIndex(i: Int) {
        if (playlist.isEmpty()) {
            txtError.text = getString(R.string.empty_playlist)
            txtError.isVisible = true
            return
        }
        index = ((i % playlist.size) + playlist.size) % playlist.size
        val channel = playlist[index]

        txtChannel.text = channel.name
        txtInfo.text = "${channel.group}  •  ${index + 1}/${playlist.size}"
        Prefs.lastChannelKey = channel.stableKey
        Prefs.pushRecent(channel.stableKey)

        retries = 0
        txtError.isVisible = false
        loading.isVisible = true
        showOverlay()

        player?.setMediaItem(StreamUtil.buildMediaItem(channel.url))
        player?.prepare()
        player?.playWhenReady = true
    }

    private fun handleError() {
        if (retries < 1) {
            retries++
            txtError.text = getString(R.string.retrying)
            txtError.isVisible = true
            handler.postDelayed({
                val p = player ?: return@postDelayed
                p.prepare()
                p.playWhenReady = true
            }, RETRY_DELAY_MS)
        } else {
            loading.isVisible = false
            txtError.text = getString(R.string.channel_unavailable)
            txtError.isVisible = true
            handler.postDelayed({ txtError.isVisible = false }, 6000)
        }
    }

    override fun onKeyDown(keyCode: Int, event: KeyEvent?): Boolean {
        when (keyCode) {
            KeyEvent.KEYCODE_DPAD_UP, KeyEvent.KEYCODE_CHANNEL_UP -> {
                playIndex(index - 1); return true
            }
            KeyEvent.KEYCODE_DPAD_DOWN, KeyEvent.KEYCODE_CHANNEL_DOWN -> {
                playIndex(index + 1); return true
            }
            KeyEvent.KEYCODE_DPAD_CENTER, KeyEvent.KEYCODE_ENTER -> {
                toggleOverlay(); return true
            }
            KeyEvent.KEYCODE_MENU -> {
                toggleOverlay(); return true
            }
            KeyEvent.KEYCODE_DPAD_RIGHT -> {
                cycleResizeMode(1); return true
            }
            KeyEvent.KEYCODE_DPAD_LEFT -> {
                cycleResizeMode(-1); return true
            }
        }
        return super.onKeyDown(keyCode, event)
    }

    private fun cycleResizeMode(direction: Int) {
        val current = playerView.resizeMode
        val next = when (current) {
            AspectRatioFrameLayout.RESIZE_MODE_FIT ->
                if (direction > 0) AspectRatioFrameLayout.RESIZE_MODE_FILL
                else AspectRatioFrameLayout.RESIZE_MODE_ZOOM
            AspectRatioFrameLayout.RESIZE_MODE_FILL ->
                if (direction > 0) AspectRatioFrameLayout.RESIZE_MODE_ZOOM
                else AspectRatioFrameLayout.RESIZE_MODE_FIT
            else ->
                if (direction > 0) AspectRatioFrameLayout.RESIZE_MODE_FIT
                else AspectRatioFrameLayout.RESIZE_MODE_FILL
        }
        playerView.resizeMode = next
        val label = when (next) {
            AspectRatioFrameLayout.RESIZE_MODE_FIT -> "Ajustar"
            AspectRatioFrameLayout.RESIZE_MODE_FILL -> "Llenar"
            else -> "Zoom"
        }
        Toast.makeText(this, label, Toast.LENGTH_SHORT).show()
        showOverlay()
    }

    private fun toggleOverlay() {
        if (overlay.isVisible) hideOverlay() else showOverlay()
    }

    private fun showOverlay() {
        overlay.isVisible = true
        handler.removeCallbacks(hideOverlayRunnable)
        handler.postDelayed(hideOverlayRunnable, OVERLAY_TIMEOUT_MS)
    }

    private fun hideOverlay() {
        overlay.isVisible = false
    }

    @SuppressLint("InlinedApi")
    private fun enterImmersiveMode() {
        @Suppress("DEPRECATION")
        window.decorView.systemUiVisibility =
            View.SYSTEM_UI_FLAG_FULLSCREEN or
                View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or
                View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY or
                View.SYSTEM_UI_FLAG_LOW_PROFILE
    }

    override fun onStop() {
        super.onStop()
        handler.removeCallbacksAndMessages(null)
        player?.release()
        player = null
        playerView.player = null
    }
}
