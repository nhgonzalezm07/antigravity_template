# AGENTS.md — Reglas del proyecto de edición de video local

## 1. Regla sagrada: Protección de `RAW`
- **PROHIBIDO** modificar, renombrar, mover, eliminar o recodificar cualquier archivo dentro de `RAW/`.
- Los archivos en `RAW/` son de **solo lectura**. Cualquier corte, audio temporal, transcripción, ficha de referencia o render debe guardarse en `transcript/`, `assets/`, `references/`, `XML/` o `output/`.

## 2. Estructura del proyecto
- `RAW/`: Grabaciones originales (solo lectura).
- `transcript/`: Transcripciones crudas y versiones compactas con marcas de tiempo, silencios y repeticiones.
- `assets/`: Capturas de pantalla, logos, imágenes de apoyo y gráficos generados.
- `audio/sfx/`: Biblioteca local de efectos de sonido (whoosh, pop, click, impactos de capítulo, etc.).
- `style/`: Reglas visuales fijas (colores, tipografías, fondos, márgenes seguros para 16:9 y 9:16).
- `references/`: Fichas de análisis de videos de referencia (ritmo, cortes, estructura y recursos).
- `XML/`: Archivos de línea de tiempo exportados para importar por capas en DaVinci Resolve.
- `output/`: Previsualizaciones y renders finales (MP4).

## 3. Entorno y ejecución en local (0 tokens en trabajo pesado)
- **Python y transcripción:** Ejecutar scripts con `uv run` usando el entorno virtual `.venv` y `faster-whisper` en local.
- **Audio y cortes:** Usar `ffmpeg` y `ffprobe` para detectar silencios reales, inspeccionar metadatos (resolución, fps, códecs) y ajustar cada punto de corte a la forma de onda para no cortar sílabas.
- **Gráficos:** Usar `HyperFrames` con caché local para renderizar únicamente los gráficos nuevos o modificados.
- **Reutilización de scripts:** Si un script local ya existe en el proyecto, reutilízalo en lugar de reescribirlo desde cero.
- **Compactación de contexto:** Para videos largos, generar primero una vista compacta de la transcripción (solo texto útil + marcas de silencio/repetición) antes de planificar la edición.

## 4. Análisis previo de referencias (opcional antes de editar)
Cuando te pase uno o más enlaces/videos de referencia (hasta 3 recomendados) para estudiar un estilo o ritmo:
1. Analiza estructura, ritmo de cortes (cada cuántos segundos cambia el plano o entra un recurso), uso de zooms, paleta, tipografías y SFX.
2. Genera una ficha limpia dentro de `references/` en Markdown con los patrones medidos y qué se traduce a nuestro estilo propio (sin copiar plantillas literalmente).
3. Antes de aplicar cualquier patrón nuevo a `style/`, pregúntame qué conservar, qué adaptar y qué descartar.

## 5. Flujo obligatorio en dos etapas (con pausas de aprobación)
Nunca ejecutes todo el flujo ni renderices gráficos de principio a fin en un solo paso.
### Audio y video separados
- Si indico un archivo de audio (`.wav`, `.mp3`, `.m4a`) y un video (`.mp4`, `.mov`) por separado dentro de `RAW/`, usa el **audio externo como pista principal** para `faster-whisper` y la detección de silencios.
- Si ambos deben ir sincronizados, calcula primero el desfase (offset) usando el audio guía de la cámara o el punto de referencia que te indique, y aplica los mismos cortes a ambas pistas en el XML de DaVinci Resolve (sin modificar los archivos en `RAW/`).

### Etapa 1: Corte limpio (Aprobación 1)
1. Transcribe el archivo indicado en `RAW/` usando `faster-whisper` y guarda el resultado en `transcript/`.
2. Detecta silencios largos y tomas repetidas usando `ffmpeg`/`ffprobe`.
3. **PAUSA 1:** Muéstrame el resumen del corte propuesto (guion limpio, tomas descartadas y duración estimada final).
4. **Espera mi confirmación ("Aprobado")** antes de pasar a la Etapa 2.

### Etapa 2: Plan visual, SFX y exportación (Aprobación 2)
1. Con el corte ya aprobado, lee las reglas de `style/` y la sección **Bitácora de correcciones** al final de este archivo.
2. Si el video es vertical (`9:16`), aplica modo dual automático (gráficos apilados y márgenes seguros para evitar botones/descripción).
3. **PAUSA 2:** Muéstrame una **tabla con el plan visual completo** antes de renderizar nada:
   - Segundo exacto
   - Tipo de acción (zoom, gráfico, overlay, captura de `assets/`)
   - Efecto de sonido de `audio/sfx/` y volumen sugerido (sin saturar ni abusar de *pops*)
   - Nota si necesito agregar algún archivo manual en `assets/`
4. **Espera mi confirmación ("Aprobado")** antes de renderizar con `HyperFrames` o generar la salida.

## 6. Salida final y compatibilidad con DaVinci Resolve
- **Por defecto:** Generar un archivo **XML** en `XML/` compatible con **DaVinci Resolve**, manteniendo el clip original de `RAW/` intacto en la pista base y colocando gráficos, overlays y SFX en pistas separadas para permitir colorización, mezcla de audio y música en DaVinci.
- **Opcional:** Exportar un MP4 de referencia o final en `output/` solo cuando lo pida explícitamente.

## 7. Reglas de comunicación y estilo
- Cuando pida un cambio visual o de ritmo (color, tamaño, fuente, volumen de SFX, posición de cámara o margen de corte), pregunta o confirma si el ajuste es **solo para este video** o **permanente**.
- Al corregir por minuto/segundo, modifica únicamente el tramo indicado en el script o código sin regenerar todo el video desde cero.
- No inventes rutas de archivos ni SFX que no existan en `audio/sfx/` o `assets/`.

## 8. Bitácora de correcciones (reglas permanentes)
Cada vez que apruebe una corrección como **permanente**, agrégala aquí con fecha (`AAAA-MM-DD`) para no repetir el error en futuros videos.

- *(Ejemplo)* `[AAAA-MM-DD] Cámara / encuadre:` Al volver de pantalla dividida a plano normal, restablecer la posición de la cámara al centro en el fotograma exacto.
- *(Ejemplo)* `[AAAA-MM-DD] Audio / SFX:` Limitar el uso de efectos de sonido a transiciones o énfasis clave para no saturar ni tapar la voz.
