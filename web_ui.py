#!/usr/bin/env python3
"""
Extractor de Audio Local Web UI (Contenido Propio).
Escucha únicamente en 127.0.0.1 por seguridad y organiza audios en carpetas definidas por el usuario.
"""
import html
import http.server
import json
import os
import re
import shutil
import subprocess
import threading
from urllib.parse import urlparse

BASE_DIR = os.path.expanduser("~/Música/Audios_Propios")
HOST = os.environ.get("AUDIO_EXTRACTOR_HOST", "127.0.0.1")
PORT = int(os.environ.get("AUDIO_EXTRACTOR_PORT", "8095"))
URL_RE = re.compile(r"^https?://[A-Za-z0-9.-]+(?::\d+)?(?:/.*)?$")
MAX_POST_BYTES = 16384

STATE = {"busy": False, "status": "Listo", "last_file": ""}
LOCK = threading.Lock()


def sanitize_folder(name: str) -> str:
    name = re.sub(r"\s+", "_", (name or "").strip())
    cleaned = re.sub(r"[^a-zA-Z0-9áéíóúÁÉÍÓÚñÑüÜ_\-]", "", name)[:60]
    return cleaned or "Personal"


def list_folders():
    os.makedirs(BASE_DIR, exist_ok=True)
    out = {}
    for entry in sorted(os.listdir(BASE_DIR)):
        p = os.path.join(BASE_DIR, entry)
        if os.path.isdir(p):
            out[entry] = sorted(f for f in os.listdir(p) if f.endswith(".mp3"))
    return out


def run_extract(url: str, folder_name: str):
    with LOCK:
        STATE["busy"] = True
        STATE["status"] = "Extrayendo audio..."
    sub = sanitize_folder(folder_name)
    target_dir = os.path.join(BASE_DIR, sub)
    os.makedirs(target_dir, exist_ok=True)
    tmp_dir = "/tmp/audio_extractor_web_tmp"
    os.makedirs(tmp_dir, exist_ok=True)
    for f in os.listdir(tmp_dir):
        try:
            os.remove(os.path.join(tmp_dir, f))
        except OSError:
            pass
    try:
        proc = subprocess.run(
            [
                "yt-dlp", "--no-playlist", "-f", "bestaudio",
                "--extract-audio", "--audio-format", "mp3", "--audio-quality", "0",
                "--output", f"{tmp_dir}/%(title)s.%(ext)s", "--", url,
            ],
            capture_output=True, text=True, timeout=180,
        )
        mp3s = [f for f in os.listdir(tmp_dir) if f.endswith(".mp3")]
        if proc.returncode != 0 or not mp3s:
            with LOCK:
                STATE["busy"] = False
                STATE["status"] = "Error al procesar la URL"
            return
        fname = mp3s[0]
        dst = os.path.join(target_dir, fname)
        if not os.path.exists(dst):
            shutil.move(os.path.join(tmp_dir, fname), dst)
        with LOCK:
            STATE["busy"] = False
            STATE["status"] = f"Guardado en {sub}/{fname}"
            STATE["last_file"] = f"{sub}/{fname}"
    except Exception:
        with LOCK:
            STATE["busy"] = False
            STATE["status"] = "Error interno o timeout"


HTML_PAGE = """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Extractor de Audio Local (Contenido Propio)</title>
<style>
  body{font-family:system-ui,sans-serif;background:#0f172a;color:#e2e8f0;max-width:720px;margin:2rem auto;padding:1rem}
  .card{background:#1e293b;padding:1.5rem;border-radius:12px;border:1px solid #334155}
  input,button{width:100%;padding:.75rem;margin:.5rem 0;border-radius:8px;border:1px solid #475569;box-sizing:border-box}
  input{background:#0f172a;color:#f8fafc}
  button{background:#10b981;color:#06281e;font-weight:700;cursor:pointer;border:none}
  .warn{font-size:.85rem;color:#94a3b8}
</style>
</head>
<body>
<div class="card">
  <h2>🎙️ Extractor de Audio Local · Contenido Propio</h2>
  <p class="warn">Uso exclusivo para recursos y URLs propias o con permiso del titular.</p>
  <input id="url" placeholder="https://... (URL de tu recurso propio o autorizado)">
  <input id="filter" placeholder="Filtro de dominio opcional (vacío = cualquier URL válida)">
  <input id="folder" value="Personal" placeholder="Nombre de carpeta destino (ej: Personal, Notas_Voz)">
  <button onclick="enviar()">Extraer Audio (.mp3)</button>
  <p id="status">Listo</p>
  <div id="library"></div>
</div>
<script>
async function refrescar(){
  const r = await fetch('/api/status');
  const d = await r.json();
  document.getElementById('status').textContent = d.status;
  const lib = document.getElementById('library');
  lib.textContent = '';
  for (const [k, files] of Object.entries(d.folders || {})) {
    const h = document.createElement('h4');
    h.textContent = '📁 ' + k + ' (' + files.length + ')';
    lib.appendChild(h);
  }
}
async function enviar(){
  const url = document.getElementById('url').value.trim();
  const filter = document.getElementById('filter').value.trim();
  const folder = document.getElementById('folder').value.trim();
  const r = await fetch('/api/extract', {
    method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({url, filter, folder})
  });
  const d = await r.json();
  document.getElementById('status').textContent = d.message || d.error || 'Procesando';
  setTimeout(refrescar, 1500);
}
refrescar();
</script>
</body></html>
"""


class Handler(http.server.BaseHTTPRequestHandler):
    def _send_sec_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")

    def _json(self, code, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self._send_sec_headers()
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/status":
            with LOCK:
                snap = dict(STATE)
            snap["folders"] = list_folders()
            self._json(200, snap)
            return
        body = HTML_PAGE.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self._send_sec_headers()
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path != "/api/extract":
            self._json(404, {"error": "Ruta no encontrada"})
            return
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > MAX_POST_BYTES:
            self._json(400, {"error": "Payload inválido"})
            return
        data = json.loads(self.rfile.read(length).decode("utf-8"))
        url = (data.get("url") or "").strip()
        filt = (data.get("filter") or "").strip().lower()
        folder = data.get("folder") or "Personal"
        if not URL_RE.match(url):
            self._json(400, {"error": "URL http(s) inválida"})
            return
        host = (urlparse(url).hostname or "").lower()
        if filt and filt not in host:
            self._json(400, {"error": "La URL no coincide con el filtro de dominio configurado"})
            return
        with LOCK:
            if STATE["busy"]:
                self._json(409, {"error": "Ya hay una extracción en curso"})
                return
        threading.Thread(target=run_extract, args=(url, folder), daemon=True).start()
        self._json(202, {"message": f"Procesando hacia carpeta {html.escape(sanitize_folder(folder))}"})

    def log_message(self, fmt, *args):
        pass


if __name__ == "__main__":
    print(f"Extractor de Audio Local Web UI en http://{HOST}:{PORT}")
    http.server.ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
