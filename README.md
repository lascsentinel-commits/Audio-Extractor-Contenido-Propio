# 🎙️ Extractor de Audio Local para Contenido Propio

Herramienta de escritorio (`Tkinter`) e interfaz web local (`127.0.0.1:8095`) para **extraer y organizar audio local únicamente de contenido propio o expresamente autorizado**.

## ✨ Características principales
- **Campo de URL libre (`http://` / `https://`):** tú decides exactamente qué URL de origen propio o autorizado procesar (sin plataformas preconfiguradas ni acopladas).
- **Filtro opcional de portapapeles a criterio del usuario:** puedes activarlo con cualquier dominio propio que indiques o dejarlo desactivado y pegar manualmente.
- **Organización por carpetas personalizadas:** elige o escribe libremente el nombre de la subcarpeta de destino (por ejemplo `Personal`, `Notas_Voz`, `Reuniones`, `Podcasts_Propios`).
- **Interfaz Web endurecida (`web_ui.py`):** escucha solo en `127.0.0.1`, cabeceras HTTP de seguridad y sanitización XSS.

## ⚡ Requisitos y ejecución
```bash
# Dependencia CLI de audio (ffmpeg / yt-dlp)
sudo apt update && sudo apt install -y ffmpeg yt-dlp python3-tk

# Modo escritorio
python3 audio_extractor.py

# Modo web local (http://127.0.0.1:8095)
bash run_web.sh
```

> **⚖️ Regla de uso lícito:** Usar esta herramienta sobre material protegido sin autorización infringe los Términos de Uso de las plataformas de terceros y las leyes de propiedad intelectual. Consulta [`DISCLAIMER.md`](./DISCLAIMER.md) y [`TERMS_OF_USE.md`](./TERMS_OF_USE.md).

---

## 🛡️ Capa de Seguridad y Mantenimiento Automatizado

Este repositorio cuenta con auditoría continua en GitHub Actions (`.github/workflows/security-scan.yml`) usando **únicamente herramientas 100% gratuitas / open-source**:

- **Detección de secretos:** `gitleaks` CLI `v8.30.1` (licencia MIT, sin cuotas ni llaves comerciales).
- **Auditoría de dependencias (CVE):** `google/osv-scanner-action` `v2.7.1` (Apache-2.0) contra la base pública OSV.
- **Análisis estático:** `Bandit`, `Ruff` (reglas de seguridad) y `ShellCheck`, además de `.github/dependabot.yml`.

> **📌 Regla obligatoria de mantenimiento:** Cada vez que se agregue una funcionalidad, módulo o mejora de seguridad, se **debe actualizar también este `README.md`** en el mismo cambio o Pull Request.


---

## 🤝 Cómo Contribuir (Humanos e IA)

¡Las mejoras de la comunidad y las propuestas asistidas por **IA** (Claude, Antigravity, Cursor, Copilot, ChatGPT) son bienvenidas mediante **Fork + Pull Request**!

- Lee la guía paso a paso en [`CONTRIBUTING.md`](./CONTRIBUTING.md).
- Nadie modifica la rama principal directamente: envía tu PR desde un Fork y el Owner lo revisará tras pasar los escáneres gratuitos de seguridad.
