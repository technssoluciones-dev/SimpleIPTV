#!/usr/bin/env node
/**
 * Descargador paralelo por rangos (para redes que limitan cada conexión).
 *
 *   node tools/par-dl.js <url> <archivo> [conexiones]
 *
 * Reanuda si el archivo destino ya existe y el servidor soporta Range.
 */
const https = require('https');
const fs = require('fs');
const path = require('path');

const [url, out, connsArg] = process.argv.slice(2);
const CONNS = Math.max(1, Math.min(32, Number(connsArg || 8)));
if (!url || !out) {
  console.error('uso: node tools/par-dl.js <url> <archivo> [conexiones]');
  process.exit(1);
}

function request(method, target, headers = {}) {
  return new Promise((resolve, reject) => {
    const req = https.request(target, { method, headers, timeout: 30000 }, (res) => {
      resolve(res);
    });
    req.on('timeout', () => req.destroy(new Error('timeout')));
    req.on('error', reject);
    req.end();
  });
}

function contentLength(res) {
  const n = Number(res.headers['content-length'] || 0);
  return Number.isFinite(n) ? n : 0;
}

async function getSize() {
  let res = await request('HEAD', url);
  if (res.statusCode >= 300 && res.statusCode < 400 && res.headers.location) {
    res.resume();
    res = await request('HEAD', new URL(res.headers.location, url).toString());
  }
  res.resume();
  return contentLength(res);
}

function downloadChunk(start, end, file, attempt = 0) {
  return new Promise((resolve, reject) => {
    const req = https.get(url, {
      headers: { Range: `bytes=${start}-${end}`, 'User-Agent': 'SimpleIPTV-downloader' },
      timeout: 45000,
    }, (res) => {
      if (res.statusCode !== 206 && res.statusCode !== 200) {
        res.resume();
        return reject(new Error(`HTTP ${res.statusCode}`));
      }
      if (res.statusCode === 200) {
        res.resume();
        return reject(new Error('el servidor ignoró Range'));
      }
      const ws = fs.createWriteStream(file);
      let written = 0;
      res.on('data', (d) => { written += d.length; process.stdout.write('.'); });
      res.pipe(ws);
      ws.on('finish', () => {
        const expected = end - start + 1;
        if (written !== expected) {
          reject(new Error(`tramo incompleto ${written}/${expected}`));
        } else resolve();
      });
      ws.on('error', reject);
      res.on('error', reject);
    });
    req.on('timeout', () => req.destroy(new Error('timeout')));
    req.on('error', (err) => {
      if (attempt < 30) {
        setTimeout(() => downloadChunk(start, end, file, attempt + 1).then(resolve, reject), 1500);
      } else reject(err);
    });
  });
}

async function appendFile(src, dst) {
  await new Promise((resolve, reject) => {
    const rs = fs.createReadStream(src);
    const ws = fs.createWriteStream(dst, { flags: 'a' });
    rs.pipe(ws);
    ws.on('finish', resolve);
    ws.on('error', reject);
    rs.on('error', reject);
  });
}

(async () => {
  const total = await getSize();
  if (!total) throw new Error('no se pudo obtener el tamaño');
  const base = fs.existsSync(out) ? fs.statSync(out).size : 0;
  console.log(`total ${(total / 1048576).toFixed(1)} MB · ya hay ${(base / 1048576).toFixed(1)} MB · ${CONNS} conexiones`);
  if (base >= total) { console.log('ya está completo'); return; }

  const remaining = total - base;
  const per = Math.ceil(remaining / CONNS);
  const parts = [];
  for (let i = 0; i < CONNS; i++) {
    const start = base + i * per;
    const end = Math.min(total - 1, start + per - 1);
    if (start > end) break;
    parts.push({ start, end, file: `${out}.part${i}` });
  }

  let last = Date.now();
  const timer = setInterval(() => {
    const done = parts.reduce((s, p) => s + (fs.existsSync(p.file) ? fs.statSync(p.file).size : 0), 0);
    console.log(`\n${((base + done) / 1048576).toFixed(1)} / ${(total / 1048576).toFixed(1)} MB`);
    last = Date.now();
  }, 4000);

  try {
    await Promise.all(parts.map(p => downloadChunk(p.start, p.end, p.file)));
    clearInterval(timer);
    for (const p of parts) {
      await appendFile(p.file, out);
      fs.unlinkSync(p.file);
    }
    console.log(`\ncompletado: ${(fs.statSync(out).size / 1048576).toFixed(1)} MB`);
  } catch (e) {
    clearInterval(timer);
    console.error(`\nerror: ${e.message}`);
    process.exit(1);
  }
})().catch(e => { console.error(e.message); process.exit(1); });
