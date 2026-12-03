#!/usr/bin/env node
/**
 * Vista en vivo del emulador Android para SimpleIPTV.
 *
 *   node tools/liveview.js           (por defecto http://127.0.0.1:7777)
 *
 * Muestra una captura del emulador cada ~1 s y permite enviar pulsaciones
 * del mando (arriba/abajo/OK/atrás) desde el navegador.
 *
 * Requiere: adb en el PATH o variable ADB apuntando a adb.exe.
 */
const http = require('http');
const { execFile } = require('child_process');

const ADB = process.env.ADB || 'adb';
const PORT = Number(process.env.PORT || 7777);
const REFRESH_MS = 1500;

let latest = null;            // último PNG
let lastShotAt = 0;
let device = 'sin dispositivo';
let lastAction = '—';
let lastError = '';
let shooting = false;         // evita acumular capturas si una tarda

function adb(args, cb) {
  execFile(ADB, args, {
    encoding: 'buffer',
    maxBuffer: 32 * 1024 * 1024,
    timeout: 15000,
  }, cb);
}

function takeShot() {
  if (shooting) return;       // la anterior aún no termina
  shooting = true;
  adb(['exec-out', 'screencap', '-p'], (err, stdout) => {
    shooting = false;
    if (!err && stdout && stdout.length > 8) {
      latest = stdout;
      lastShotAt = Date.now();
      lastError = '';
    } else {
      lastError = err ? String(err.message) : 'captura vacía';
    }
  });
}

function refreshDevice() {
  adb(['shell', 'getprop', 'ro.product.model'], (err, out) => {
    if (!err && out) {
      const model = out.toString().trim();
      if (model) device = model;
    }
  });
}

function sendKey(code, longPress, done) {
  const args = longPress
    ? ['shell', 'input', 'keyevent', '--longpress', code]
    : ['shell', 'input', 'keyevent', code];
  adb(args, (err) => {
    lastAction = `${longPress ? 'mantener ' : ''}${code}`;
    if (err) lastError = String(err.message);
    if (done) done(err);
  });
}

setInterval(takeShot, REFRESH_MS);
setInterval(refreshDevice, 5000);
takeShot();
refreshDevice();

const PAGE = `<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SimpleIPTV · en vivo</title>
<style>
  :root { --bg:#100507; --panel:#1c0a0d; --red:#e50914; --txt:#f5e9ea; --muted:#a98a8e; }
  * { box-sizing:border-box; }
  body { margin:0; background:radial-gradient(1200px 600px at 50% 0%,#2a0a10,var(--bg));
         color:var(--txt); font-family:system-ui,Segoe UI,Roboto,sans-serif; }
  header { display:flex; align-items:center; gap:12px; padding:14px 20px; }
  header h1 { font-size:16px; letter-spacing:2px; margin:0; font-weight:800; }
  header h1 span { color:var(--red); }
  #status { margin-left:auto; font-size:12px; color:var(--muted); }
  .wrap { display:grid; grid-template-columns:minmax(0,1fr) 250px; gap:16px; padding:0 20px 20px; }
  .screen { background:#000; border:1px solid #3a1418; border-radius:12px; overflow:hidden;
            box-shadow:0 12px 40px #0008; display:flex; align-items:center; justify-content:center;
            min-height:260px; }
  #shot { width:100%; display:block; image-rendering:auto; }
  .pad { background:var(--panel); border:1px solid #3a1418; border-radius:12px; padding:14px; }
  .pad h2 { font-size:12px; text-transform:uppercase; letter-spacing:1.5px; color:var(--muted); margin:0 0 12px; }
  .grid { display:grid; grid-template-columns:1fr 1fr; gap:8px; }
  button { appearance:none; border:1px solid #522027; background:#2a0d12; color:var(--txt);
           padding:12px 8px; border-radius:9px; font-size:13px; font-weight:600; cursor:pointer; }
  button:hover { background:#3c1118; border-color:var(--red); }
  button:active { transform:translateY(1px); background:var(--red); }
  .wide { grid-column:1 / -1; }
  #log { margin-top:14px; font-size:11px; color:var(--muted); line-height:1.5; word-break:break-word; }
  #log b { color:var(--txt); }
  @media (max-width:820px){ .wrap{grid-template-columns:1fr} .pad{order:-1} }
</style>
</head>
<body>
<header>
  <h1>SIMPLE<span>IPTV</span> · EN VIVO</h1>
  <div id="status">conectando…</div>
</header>
<div class="wrap">
  <div class="screen"><img id="shot" alt="Captura del emulador"></div>
  <aside class="pad">
    <h2>Mando</h2>
    <div class="grid">
      <button onclick="key('KEYCODE_DPAD_UP')">▲ Canal −</button>
      <button onclick="key('KEYCODE_DPAD_DOWN')">▼ Canal +</button>
      <button class="wide" onclick="key('KEYCODE_DPAD_CENTER')">OK · info</button>
      <button class="wide" onclick="key('KEYCODE_DPAD_CENTER',true)">Mantener OK · ⭐ favorito</button>
      <button onclick="key('KEYCODE_DPAD_LEFT')">◀ Aspecto</button>
      <button onclick="key('KEYCODE_DPAD_RIGHT')">Aspecto ▶</button>
      <button onclick="key('KEYCODE_BACK')">ATRÁS</button>
      <button onclick="key('KEYCODE_HOME')">HOME</button>
      <button onclick="key('KEYCODE_MENU')">MENÚ</button>
      <button onclick="key('KEYCODE_CHANNEL_UP')">CH +</button>
    </div>
    <div id="log"><b>Última acción:</b> <span id="action">—</span><br><span id="error"></span></div>
  </aside>
</div>
<script>
  const img = document.getElementById('shot');
  const statusEl = document.getElementById('status');
  const actionEl = document.getElementById('action');
  const errorEl = document.getElementById('error');
  function tick(){ img.src = '/shot.png?t=' + Date.now(); }
  tick(); setInterval(tick, 900);
  async function poll(){
    try {
      const r = await fetch('/status?t=' + Date.now());
      const s = await r.json();
      statusEl.textContent = s.device + ' · ' + s.age + 's · ' + (s.ok ? 'en línea' : 'sin señal');
      actionEl.textContent = s.action;
      errorEl.textContent = s.error || '';
    } catch(e) { statusEl.textContent = 'servidor no disponible'; }
  }
  poll(); setInterval(poll, 1500);
  function key(code, longPress){
    fetch('/key?code=' + encodeURIComponent(code) + (longPress ? '&long=1' : ''), {method:'POST'})
      .then(poll).catch(()=>{});
  }
</script>
</body>
</html>`;

const server = http.createServer((req, res) => {
  const url = new URL(req.url, 'http://localhost');
  if (url.pathname === '/') {
    res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
    res.end(PAGE);
    return;
  }
  if (url.pathname === '/shot.png') {
    if (!latest) { res.writeHead(503); res.end('sin captura'); return; }
    res.writeHead(200, { 'Content-Type': 'image/png', 'Cache-Control': 'no-store' });
    res.end(latest);
    return;
  }
  if (url.pathname === '/status') {
    const age = lastShotAt ? Math.round((Date.now() - lastShotAt) / 1000) : -1;
    res.writeHead(200, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' });
    res.end(JSON.stringify({
      device, age, ok: age >= 0 && age < 4, action: lastAction, error: lastError
    }));
    return;
  }
  if (url.pathname === '/key' && req.method === 'POST') {
    const code = (url.searchParams.get('code') || '').replace(/[^A-Z0-9_]/gi, '');
    if (!code) { res.writeHead(400); res.end('code requerido'); return; }
    sendKey(code, url.searchParams.get('long') === '1', () => {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end('{"ok":true}');
    });
    return;
  }
  res.writeHead(404); res.end('no encontrado');
});

server.listen(PORT, '127.0.0.1', () => {
  console.log(`Vista en vivo: http://127.0.0.1:${PORT}`);
});
