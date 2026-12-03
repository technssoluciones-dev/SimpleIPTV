package com.simpleiptv.player.ui

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.widget.Button
import android.widget.EditText
import android.widget.ProgressBar
import android.widget.TextView
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.view.isVisible
import androidx.lifecycle.lifecycleScope
import com.simpleiptv.player.R
import com.simpleiptv.player.data.ChannelRepository
import com.simpleiptv.player.data.LoadReport
import com.simpleiptv.player.data.Prefs
import kotlinx.coroutines.launch

/**
 * Primera configuración: importar la lista M3U por URL o desde un archivo local.
 * La app no incluye ninguna lista: es un reproductor neutral.
 */
class SetupActivity : AppCompatActivity() {

    private lateinit var etUrl: EditText
    private lateinit var btnLoadUrl: Button
    private lateinit var btnPickFile: Button
    private lateinit var progress: ProgressBar
    private lateinit var status: TextView

    private val pickFile = registerForActivityResult(
        ActivityResultContracts.OpenDocument()
    ) { uri: Uri? -> if (uri != null) loadFile(uri) }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Prefs.init(applicationContext)
        setContentView(R.layout.activity_setup)

        etUrl = findViewById(R.id.etUrl)
        btnLoadUrl = findViewById(R.id.btnLoadUrl)
        btnPickFile = findViewById(R.id.btnPickFile)
        progress = findViewById(R.id.progress)
        status = findViewById(R.id.status)

        btnLoadUrl.setOnClickListener {
            val url = etUrl.text.toString().trim()
            if (!url.startsWith("http://") && !url.startsWith("https://")) {
                status.text = getString(R.string.invalid_url)
                return@setOnClickListener
            }
            progress.isVisible = true
            status.text = getString(R.string.downloading)
            lifecycleScope.launch {
                val report = ChannelRepository.loadFromUrl(this@SetupActivity, url)
                showResult(report)
            }
        }

        btnPickFile.setOnClickListener {
            pickFile.launch(arrayOf("*/*"))
        }
    }

    private fun loadFile(uri: Uri) {
        try {
            contentResolver.takePersistableUriPermission(
                uri, Intent.FLAG_GRANT_READ_URI_PERMISSION
            )
        } catch (_: Exception) {
            // Algunos proveedores no otorgan permiso persistente; la lectura igual funciona ahora
        }
        progress.isVisible = true
        status.text = getString(R.string.reading_file)
        lifecycleScope.launch {
            val report = ChannelRepository.loadFromUri(this@SetupActivity, uri)
            showResult(report)
        }
    }

    private fun showResult(report: LoadReport) {
        progress.isVisible = false
        if (report.channels > 0) {
            status.text = getString(R.string.list_loaded, report.channels, report.groups)
            Toast.makeText(this, R.string.ready, Toast.LENGTH_SHORT).show()
            startActivity(Intent(this, MainActivity::class.java))
            finish()
        } else {
            status.text = getString(R.string.list_error, report.message)
        }
    }
}
