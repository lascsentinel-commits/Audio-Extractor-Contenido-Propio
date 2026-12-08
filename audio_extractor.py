#!/usr/bin/env python3
"""
Extractor de Audio Local para Contenido Propio.
Permite extraer pistas de audio hacia carpetas organizadas por el usuario
desde URLs propias o autorizadas (sin filtros ni referencias a plataformas de terceros).
"""
import os
import re
import shutil
import signal
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from urllib.parse import urlparse

signal.signal(signal.SIGTSTP, signal.SIG_IGN)
signal.signal(signal.SIGINT, lambda s, f: os._exit(0))

BASE_DIR = os.path.expanduser("~/Música/Audios_Propios")
URL_RE = re.compile(r"^https?://[A-Za-z0-9.-]+(?::\d+)?(?:/.*)?$")
DEFAULT_FOLDERS = ["Personal", "Notas_Voz", "Reuniones", "Podcasts_Propios", "Proyectos"]


def sanitize_folder(name: str) -> str:
    name = re.sub(r"\s+", "_", (name or "").strip())
    cleaned = re.sub(r"[^a-zA-Z0-9áéíóúÁÉÍÓÚñÑüÜ_\-]", "", name)[:60]
    return cleaned or "Personal"


def domain_matches(url: str, domain_filter: str) -> bool:
    if not URL_RE.match(url):
        return False
    filt = (domain_filter or "").strip().lower()
    if not filt:
        return True
    host = (urlparse(url).hostname or "").lower()
    return filt in host


class AudioExtractorApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Extractor de Audio Local (Contenido Propio)")
        self.root.geometry("580x500")
        self.root.configure(bg="#121212")

        self.base_directory = BASE_DIR
        os.makedirs(self.base_directory, exist_ok=True)
        self.last_clip = ""
        self.descargando = False
        self._proc = None

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TProgressbar", thickness=14, troughcolor="#1E1E1E", background="#10B981")

        tk.Label(
            root,
            text="🎙️ EXTRACTOR DE AUDIO LOCAL · CONTENIDO PROPIO",
            font=("Arial", 12, "bold"),
            fg="#10B981",
            bg="#121212",
        ).pack(pady=(10, 4))

        tk.Label(
            root,
            text="Solo para archivos y URLs propias o con autorización expresa del titular.",
            font=("Arial", 8),
            fg="#9CA3AF",
            bg="#121212",
        ).pack(pady=(0, 8))

        # Carpeta base
        f_base = tk.Frame(root, bg="#121212")
        f_base.pack(fill=tk.X, padx=20, pady=2)
        tk.Button(
            f_base, text="📂 Carpeta base", font=("Arial", 9, "bold"),
            fg="#FFF", bg="#1F2937", command=self.select_folder
        ).pack(side=tk.LEFT)
        self.path_label = tk.Label(
            f_base, text=f" {self.base_directory}", font=("Arial", 8), fg="#D1D5DB", bg="#121212"
        )
        self.path_label.pack(side=tk.LEFT, padx=6)

        # Campo libre de URL
        f_url = tk.Frame(root, bg="#121212")
        f_url.pack(fill=tk.X, padx=20, pady=(10, 2))
        tk.Label(f_url, text="🔗 URL del recurso propio/autorizado:", font=("Arial", 9, "bold"), fg="#E5E7EB", bg="#121212").pack(anchor=tk.W)
        self.url_var = tk.StringVar()
        tk.Entry(f_url, textvariable=self.url_var, font=("Arial", 10), bg="#1F2937", fg="#FFF", insertbackground="#FFF").pack(fill=tk.X, pady=3)

        # Filtro opcional de dominio para portapapeles (a criterio del usuario)
        f_clip = tk.Frame(root, bg="#121212")
        f_clip.pack(fill=tk.X, padx=20, pady=4)
        self.watch_clip_var = tk.BooleanVar(value=False)
        tk.Checkbutton(
            f_clip, text="Detectar URLs en portapapeles", variable=self.watch_clip_var,
            fg="#D1D5DB", bg="#121212", selectcolor="#1F2937", activebackground="#121212"
        ).pack(side=tk.LEFT)
        tk.Label(f_clip, text="Filtro dominio (opcional):", font=("Arial", 8), fg="#9CA3AF", bg="#121212").pack(side=tk.LEFT, padx=(10, 4))
        self.filter_var = tk.StringVar(value="")
        tk.Entry(f_clip, textvariable=self.filter_var, width=20, font=("Arial", 9), bg="#1F2937", fg="#FFF", insertbackground="#FFF").pack(side=tk.LEFT)

        tk.Button(
            root, text="📋 Pegar URL desde portapapeles", font=("Arial", 9, "bold"),
            fg="#FFF", bg="#374151", command=self.paste_clipboard
        ).pack(pady=4)

        # Carpeta de organización definida por el usuario
        f_sub = tk.Frame(root, bg="#121212")
        f_sub.pack(fill=tk.X, padx=20, pady=(8, 4))
        tk.Label(f_sub, text="📁 Subcarpeta destino (elige o escribe el nombre):", font=("Arial", 9, "bold"), fg="#FBBF24", bg="#121212").pack(anchor=tk.W)
        self.folder_var = tk.StringVar(value="Personal")
        tk.Entry(f_sub, textvariable=self.folder_var, font=("Arial", 10), bg="#1F2937", fg="#FFF", insertbackground="#FFF").pack(fill=tk.X, pady=3)

        f_presets = tk.Frame(f_sub, bg="#121212")
        f_presets.pack(fill=tk.X, pady=2)
        for fname in DEFAULT_FOLDERS:
            tk.Button(
                f_presets, text=fname, font=("Arial", 8, "bold"),
                fg="#FFF", bg="#374151", command=lambda n=fname: self.folder_var.set(n)
            ).pack(side=tk.LEFT, padx=3)

        # Acciones principales
        f_act = tk.Frame(root, bg="#121212")
        f_act.pack(pady=10)
        self.go_btn = tk.Button(
            f_act, text="⬇️ Extraer Audio (.mp3)", font=("Arial", 10, "bold"),
            fg="#111", bg="#10B981", width=22, command=self.start_extract
        )
        self.go_btn.pack(side=tk.LEFT, padx=6)
        self.cancel_btn = tk.Button(
            f_act, text="⏹ Cancelar", font=("Arial", 9, "bold"),
            fg="#FFF", bg="#DC2626", state=tk.DISABLED, command=self._cancelar
        )
        self.cancel_btn.pack(side=tk.LEFT, padx=6)

        self.status_label = tk.Label(root, text="Listo", font=("Arial", 10), fg="#38BDF8", bg="#121212")
        self.status_label.pack(pady=4)
        self.progress = ttk.Progressbar(root, mode="indeterminate", style="TProgressbar")
        self.progress.pack(fill=tk.X, padx=30, pady=4)

        self.root.after(1000, self._poll_clipboard)

    def _poll_clipboard(self):
        if self.watch_clip_var.get():
            try:
                clip = self.root.clipboard_get().strip()
                if clip != self.last_clip and domain_matches(clip, self.filter_var.get()):
                    self.last_clip = clip
                    self.url_var.set(clip)
                    self.status_label.config(text="🔗 URL válida detectada en portapapeles", fg="#10B981")
            except Exception:
                pass
        self.root.after(1000, self._poll_clipboard)

    def paste_clipboard(self):
        try:
            clip = self.root.clipboard_get().strip()
            if not URL_RE.match(clip):
                messagebox.showinfo("URL inválida", "El portapapeles no contiene una URL http:// o https:// válida.")
                return
            self.url_var.set(clip)
            self.status_label.config(text="📋 URL pegada desde portapapeles", fg="#10B981")
        except Exception:
            messagebox.showerror("Error", "No se pudo leer el portapapeles.")

    def select_folder(self):
        sel = filedialog.askdirectory(initialdir=self.base_directory)
        if sel:
            self.base_directory = sel
            self.path_label.config(text=f" {sel}")

    def start_extract(self):
        if self.descargando:
            return
        url = self.url_var.get().strip()
        if not domain_matches(url, self.filter_var.get()):
            messagebox.showwarning("URL requerida", "Ingresa una URL http(s) válida que coincida con tu filtro opcional.")
            return
        sub = sanitize_folder(self.folder_var.get())
        target_dir = os.path.join(self.base_directory, sub)
        os.makedirs(target_dir, exist_ok=True)
        self._descargar(url, target_dir)

    def _cancelar(self):
        if self._proc:
            self._proc.kill()
            self._proc = None
            self._fin(False, "⏹ Cancelado por usuario")

    def _descargar(self, url: str, target_dir: str):
        self.descargando = True
        self.progress.start(10)
        self.cancel_btn.config(state=tk.NORMAL)
        self.status_label.config(text="📥 Extrayendo audio...", fg="#FBBF24")
        self.root.update()

        def tarea():
            tmp_dir = "/tmp/audio_extractor_tmp"
            os.makedirs(tmp_dir, exist_ok=True)
            for f in os.listdir(tmp_dir):
                try:
                    os.remove(os.path.join(tmp_dir, f))
                except OSError:
                    pass
            try:
                self._proc = subprocess.Popen(
                    [
                        "yt-dlp", "--no-playlist", "-f", "bestaudio",
                        "--extract-audio", "--audio-format", "mp3", "--audio-quality", "0",
                        "--output", f"{tmp_dir}/%(title)s.%(ext)s", "--", url,
                    ],
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                )
                self._proc.wait(timeout=180)
                self._proc = None
                mp3s = [f for f in os.listdir(tmp_dir) if f.endswith(".mp3")]
                if not mp3s:
                    self.root.after(0, lambda: self._fin(False, "❌ No se generó archivo MP3"))
                    return
                fname = mp3s[0]
                src = os.path.join(tmp_dir, fname)
                dst = os.path.join(target_dir, fname)
                if os.path.exists(dst):
                    os.remove(src)
                    self.root.after(0, lambda: self._fin(True, f"✅ Ya existe en {os.path.basename(target_dir)}/"))
                else:
                    shutil.move(src, dst)
                    self.root.after(0, lambda: self._fin(True, f"✅ {os.path.basename(target_dir)}/{fname}"))
            except subprocess.TimeoutExpired:
                if self._proc:
                    self._proc.kill()
                    self._proc = None
                self.root.after(0, lambda: self._fin(False, "⏰ Tiempo agotado (180s)."))
            except Exception as exc:
                self.root.after(0, lambda e=exc: self._fin(False, f"❌ {str(e)[:80]}"))

        threading.Thread(target=tarea, daemon=True).start()

    def _fin(self, exito: bool, msg: str):
        self.descargando = False
        self.cancel_btn.config(state=tk.DISABLED)
        self.progress.stop()
        self.status_label.config(text=msg, fg="#10B981" if exito else "#EF4444")


if __name__ == "__main__":
    root = tk.Tk()
    root.protocol("WM_DELETE_WINDOW", lambda: (root.destroy(), os._exit(0)))
    root.bind("<Escape>", lambda e: (root.destroy(), os._exit(0)))
    AudioExtractorApp(root)
    try:
        root.mainloop()
    except Exception:
        root.destroy()
