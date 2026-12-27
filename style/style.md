# Reglas visuales y de estilo (permanentes)

Creadas el `2026-12-27` a partir de la edición aprobada del proyecto **Blue / BBVA**.

## 1. Paleta de color
- **Primario (Fondo / Navy):** `#072146`
- **Secundario (Azul corporativo):** `#1464A5`
- **Acento (Cian):** `#2DCCCD`
- **Texto principal:** `#FFFFFF`
- **Texto secundario:** `#D4E4F7`
- **Superficie translúcida de overlays:** `rgba(7, 33, 70, 0.88)` con borde sutil `rgba(45, 204, 205, 0.55)`

## 2. Tipografía
- Familia principal: Sans-serif limpia (`Inter`, `Helvetica Neue`, `Arial`, `sans-serif`)
- Títulos / hooks: Bold (`700`)
- Lower thirds / callouts: SemiBold (`600`)
- Subtítulos y notas secundarias: Regular/Medium (`400`–`500`)

## 3. Márgenes seguros y composición
### Horizontal (`16:9` / `1916×952` o `1920×1080`)
- Margen horizontal seguro: `5%` (~`96 px` en 1920 px de ancho)
- Margen vertical seguro: `5%`–`6%` (~`54 px` en 1080 px / `48 px` en 952 px)
- Lower thirds alineados en el tercio inferior izquierdo, sin tapar controles o zona central del video.
- Callouts laterales compactos a la derecha o superior izquierda según composición.

### Vertical (`9:16` / `1080×1920`) — Modo dual automático
- Margen superior seguro: `12%` (`230 px`)
- Margen inferior seguro: `20%` (`384 px`, libre de descripción/controles)
- Margen derecho seguro: `15%` (`162 px`, libre de botones de interacción)
- Gráficos apilados verticalmente dentro de la zona central segura.

## 4. Audio y mezcla base
- **Voz principal (A1):** objetivo `-16 LUFS`, pico máximo `-3 dB`
- **Música de fondo (A2):** `-21 dB` bajo voz, `fade-in` `0.5 s`, `fade-out` `2.0 s`
- **SFX (A3+):** solo en transiciones o énfasis clave, únicamente archivos existentes en `audio/sfx/`.
