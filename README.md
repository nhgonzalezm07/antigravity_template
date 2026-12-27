# Antigravity Model Editor — Guía de instalación y uso

Plantilla local de edición de video en dos etapas:

1. **Etapa 1 (`scripts/stage1_analyze.py`):** Inspección de metadatos (`ffprobe`), transcripción local (`faster-whisper`), detección de silencios ajustada a la forma de onda, sugerencia de tomas repetidas y cálculo de desfase (offset) entre audio externo y video.
2. **Gráficos (`scripts/render_overlays.swift`):** Renderizado de overlays PNG con transparencia a partir de `assets/overlays/overlays_spec.json` *(requiere macOS por `AppKit`)*.
3. **Exportación (`scripts/build_davinci_xml.py`):** Generación de línea de tiempo FCP7 XML (`xmeml v5`) por capas para importar en **DaVinci Resolve** sin tocar los archivos originales en `raw/`.

---

## 1. Requisitos del sistema

| Herramienta | Uso | macOS | Linux | Windows |
| :--- | :--- | :---: | :---: | :---: |
| **`uv`** | Entorno virtual y ejecución de scripts Python | Sí | Sí | Sí |
| **`ffmpeg` / `ffprobe`** | Metadatos, decodificación PCM y detección de silencios | Sí | Sí | Sí |
| **`swift` (Xcode CLT)** | Render de overlays (`scripts/render_overlays.swift`) | Sí | No (`AppKit`) | No (`AppKit`) |
| **DaVinci Resolve** | Importar el XML final por capas | Opcional | Opcional | Opcional |

> **Nota sobre compatibilidad:** `stage1_analyze.py` y `build_davinci_xml.py` funcionan en macOS, Linux y Windows. `render_overlays.swift` usa `AppKit` y solo corre en macOS.

---

## 2. Instalación en un equipo nuevo

### A. Instalar `uv` y `ffmpeg`

#### macOS (Homebrew)
```bash
brew install uv ffmpeg
xcode-select --install
```
*(Solo necesitas `xcode-select --install` si `swift --version` no está disponible.)*

#### Linux (Ubuntu / Debian)
```bash
sudo apt update && sudo apt install -y ffmpeg
curl -LsSf https://astral.sh/uv/install.sh | sh
```

#### Windows (PowerShell + winget)
```powershell
winget install --id Gyan.FFmpeg -e
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```
*(Reinicia la terminal después de instalar para actualizar el `PATH`.)*

---

### B. Configurar el proyecto y el entorno virtual `.venv`

Sitúate en la raíz del repositorio (`Antigravity_model_editor/`) y crea el entorno virtual con las dependencias usadas por los scripts (`faster-whisper` y `numpy`):

#### macOS / Linux
```bash
# 1. Asegurar estructura de carpetas
mkdir -p raw transcript assets/overlays audio/sfx style references xml output

# 2. Crear el entorno virtual local
uv venv .venv

# 3. Instalar dependencias Python
uv pip install --python .venv/bin/python faster-whisper numpy
```

#### Windows (PowerShell)
```powershell
# 1. Asegurar estructura de carpetas
New-Item -ItemType Directory -Force raw, transcript, assets\overlays, audio\sfx, style, references, xml, output

# 2. Crear el entorno virtual local
uv venv .venv

# 3. Instalar dependencias Python
uv pip install --python .venv\Scripts\python.exe faster-whisper numpy
```

> Si en un equipo nuevo quieres fijar la misma versión de Python que usa esta plantilla:
> ```bash
> uv venv .venv --python 3.14
> ```

---

### C. Verificar la instalación

#### macOS / Linux
```bash
uv --version
ffmpeg -version | head -n 1
ffprobe -version | head -n 1
swift --version
.venv/bin/python -c "import faster_whisper, numpy; print('Python OK')"
```

#### Windows (PowerShell)
```powershell
uv --version
ffmpeg -version | Select-Object -First 1
ffprobe -version | Select-Object -First 1
.venv\Scripts\python.exe -c "import faster_whisper, numpy; print('Python OK')"
```

---

## 3. Estructura de carpetas

```text
Antigravity_model_editor/
├── AGENTS.MD                     # Reglas del proyecto y flujo en 2 etapas
├── raw/                          # Grabaciones originales (SOLO LECTURA)
├── transcript/                   # stage1_analysis.json y stage1_compact.md
├── assets/
│   └── overlays/                 # overlays_spec.json y PNG transparentes
├── audio/
│   └── sfx/                      # Efectos de sonido locales
├── style/
│   ├── palette.json              # Paleta, tipografías, márgenes y niveles de audio
│   └── style.md                  # Guía visual permanente
├── references/                   # Fichas de análisis de videos de referencia
├── scripts/
│   ├── stage1_analyze.py         # Análisis y transcripción (Etapa 1)
│   ├── render_overlays.swift     # Render de PNG transparentes (solo macOS)
│   └── build_davinci_xml.py      # Generador de línea de tiempo para DaVinci
├── xml/                          # Archivos .xml exportados
└── output/                       # Renders finales o previsualizaciones MP4
```

> **Regla importante:** Nunca modifiques, renombres ni elimines archivos dentro de `raw/`. En Linux (sistema de archivos sensible a mayúsculas/minúsculas), mantén los nombres en minúsculas (`raw/`, `xml/`, `transcript/`, `assets/overlays/`) tal como los esperan los scripts.

---

## 4. Comandos de ejecución del flujo

### Paso 1: Análisis y transcripción (Etapa 1)

Genera `transcript/stage1_analysis.json` y `transcript/stage1_compact.md`.

#### macOS / Linux (ejemplo con varios audios y video)
```bash
uv run --python .venv/bin/python scripts/stage1_analyze.py \
  --audio "raw/Parte 1.mp3" "raw/Parte 2.mp3" "raw/Parte 3.mp3" \
  --video "raw/Video.mov" \
  --model small \
  --language es
```

#### Windows (PowerShell)
```powershell
uv run --python .venv\Scripts\python.exe scripts\stage1_analyze.py `
  --audio "raw\Parte 1.mp3" "raw\Parte 2.mp3" "raw\Parte 3.mp3" `
  --video "raw\Video.mov" `
  --model small `
  --language es
```

#### Solo audio (sin video)
```bash
uv run --python .venv/bin/python scripts/stage1_analyze.py \
  --audio "raw/Parte 1.mp3" \
  --model small \
  --language es
```

#### Opciones disponibles en `stage1_analyze.py`
| Parámetro | Por defecto | Descripción |
| :--- | :--- | :--- |
| `--audio` | *(requerido)* | Uno o más archivos de voz en orden |
| `--video` | `None` | Video principal opcional (para metadatos y offset de audio) |
| `--out-dir` | `transcript` | Carpeta de salida para JSON y Markdown |
| `--model` | `small` | Modelo de `faster-whisper` (`tiny`, `base`, `small`, `medium`, `large-v3`) |
| `--language` | `es` | Código de idioma (por ejemplo `es`, `en`) |
| `--noise-db` | `-35.0` | Umbral de silencio en dB para `ffmpeg silencedetect` |
| `--min-silence` | `0.4` | Duración mínima de silencio (en segundos) |
| `--pad` | `0.08` | Margen de seguridad (s) para no cortar sílabas |

> La primera vez que uses un modelo de `faster-whisper` (ej. `small`), se requiere conexión a internet para descargarlo en caché local. Después funciona offline.

---

### Paso 2: Renderizar overlays PNG (macOS)

Lee `assets/overlays/overlays_spec.json` y genera cada PNG transparente en la ruta indicada en el campo `"file"`.

```bash
# Usando el archivo por defecto
swift scripts/render_overlays.swift

# O indicando un spec personalizado
swift scripts/render_overlays.swift assets/overlays/overlays_spec.json
```

---

### Paso 3: Generar el XML para DaVinci Resolve

Crea un archivo FCP7 XML (`xmeml v5`) con:
- **V1:** Video principal ajustado en velocidad a la duración limpia de la voz.
- **V2:** Overlays PNG transparentes.
- **A1:** Clips de voz cortados según los silencios detectados.
- **A2 / A3:** Música de fondo (L/R) con ganancia en dB y *keyframes* de fade-in / fade-out.

#### macOS / Linux
```bash
uv run --python .venv/bin/python scripts/build_davinci_xml.py \
  --analysis transcript/stage1_analysis.json \
  --overlays assets/overlays/overlays_spec.json \
  --music "raw/Fondo.mp3" \
  --music-db -21.0 \
  --fade-in 0.5 \
  --fade-out 2.0 \
  --fps 30 \
  --name "Blue_BBVA_Edit" \
  --out xml/blue_bbva_edit.xml
```

#### Windows (PowerShell)
```powershell
uv run --python .venv\Scripts\python.exe scripts\build_davinci_xml.py `
  --analysis transcript\stage1_analysis.json `
  --overlays assets\overlays\overlays_spec.json `
  --music "raw\Fondo.mp3" `
  --music-db -21.0 `
  --fade-in 0.5 `
  --fade-out 2.0 `
  --fps 30 `
  --name "Blue_BBVA_Edit" `
  --out xml\blue_bbva_edit.xml
```

#### Opciones disponibles en `build_davinci_xml.py`
| Parámetro | Por defecto | Descripción |
| :--- | :--- | :--- |
| `--analysis` | `transcript/stage1_analysis.json` | Salida JSON de la Etapa 1 |
| `--overlays` | `assets/overlays/overlays_spec.json` | Especificación de overlays PNG |
| `--music` | `raw/Fondo.mp3` | Pista de música de fondo |
| `--music-db` | `-21.0` | Ganancia de la música en dB |
| `--fade-in` | `0.5` | Duración de fade-in (s) |
| `--fade-out` | `2.0` | Duración de fade-out (s) |
| `--fps` | `30` | Fotogramas por segundo de la secuencia |
| `--name` | `Blue_BBVA_Edit` | Nombre de la secuencia en DaVinci |
| `--out` | `xml/blue_bbva_edit.xml` | Ruta del XML generado |

---

## 5. Importar el XML en DaVinci Resolve (en otro equipo)

1. Copia la carpeta del proyecto (incluyendo `raw/` y `assets/overlays/`).
2. Vuelve a ejecutar `scripts/build_davinci_xml.py` en el equipo destino para que el XML guarde las rutas absolutas (`file://localhost/...`) correctas de ese equipo.
3. En DaVinci Resolve: **File → Import → Timeline…** y selecciona el archivo en `xml/`.
4. Si abriste un XML generado en otro equipo y aparecen clips offline: **Click derecho en el clip o bin → Relink Selected Clips…** y apunta a `raw/` o `assets/overlays/`.

---

## 6. Solución rápida de problemas

- **`ffprobe: command not found` / `FileNotFoundError`:** Instala `ffmpeg` y asegúrate de que `ffmpeg` y `ffprobe` estén en el `PATH`.
- **`No module named faster_whisper` o `numpy`:** Revisa que estés usando `--python .venv/bin/python` (macOS/Linux) o `--python .venv\Scripts\python.exe` (Windows) y que ejecutaste `uv pip install`.
- **Error al compilar `render_overlays.swift` en Linux/Windows:** Ese script depende de `AppKit` (framework nativo de macOS). En otros sistemas, genera los PNG con una alternativa multiplataforma o reutiliza los PNG ya exportados en `assets/overlays/`.
- **Error descargando el modelo Whisper:** Verifica tu conexión a internet durante la primera ejecución o usa un modelo más ligero (`--model base` o `--model tiny`).
- **`audio_stream` ausente en el video (`manual_sync_required`):** Si el video en `raw/` no tiene pista de audio guía, `stage1_analyze.py` lo reportará en `transcript/stage1_compact.md`; la alineación deberá hacerse manualmente en DaVinci Resolve.
