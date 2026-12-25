# HUMO Phase 1.3 — Auditoría de Integración MODIS MCD64A1 (`MCD64A1_INTEGRATION_REVIEW.md`)

**Auditoría científica independiente — Fecha:** 2026-12-25  
**Código auditado:** [mcd64a1.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/validation/mcd64a1.py)  
**Artefacto auditado:** [mcd64a1_evidence.json](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/data/platform/validation/v1_3/mcd64a1_evidence.json)  
**Salida reproducible:** [evidence_mcd_trace_audit.json](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3_independent/outputs/evidence_mcd_trace_audit.json)

---

## 1. Diagnóstico del artefacto `mcd64a1_evidence.json`

Sobre los **38 eventos** evaluados:
- **37 eventos** reportan `status: "not_detected"`, `items_checked: []`, `burned_pixels: 0`, `mcd64a1_burned_ha: 0.0`.
- **1 evento** reporta `status: "no_items"`.
- **0 ítems fueron efectivamente leídos en toda la corrida** (`non_empty_items_checked: 0`, `total_burned_pixels: 0`).

En consecuencia, **MODIS MCD64A1 aportó exactamente cero evidencia científica** a Phase 1.3, pese a figurar en el pipeline como fuente de validación cruzada.

---

## 2. Causa raíz reproducida en vivo: Error HTTP 403 silenciado como "No Detectado"

Al reproducir [mcd64a1.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/validation/mcd64a1.py#L40-L89) contra Microsoft Planetary Computer sobre el incendio Arroyo Centinela (`EVT-20240126-4280S-7162W-cef0c04d`, `5.971 ha` oficiales):

1. La consulta STAC (`modis-64A1-061`) devuelve correctamente **3 features** (ej. `MCD64A1.A2024061.h12v13.061.2024134002803`).
2. `mcd64a1.py` solicita un token a `https://planetarycomputer.microsoft.com/api/sas/v1/token/modis-64A1-061` (HTTP 200) y concatena `f"{href}{sep}{sas_token}"`.
3. Al abrir ese COG sinusoidal con `rasterio.open(signed_href)`, el servidor responde **`RasterioIOError: HTTP response code: 403`**.
4. La cláusula `except Exception: continue` en [mcd64a1.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/validation/mcd64a1.py#L88-L89) **traga silenciosamente el error 403**, deja `items_checked = []`, y devuelve `status = "not_detected"` con `0.0 ha` — **confundiendo un fallo de autenticación HTTP con ausencia física de área quemada**.
5. Al reemplazar el endpoint `/token/...` por el endpoint correcto de firma por asset `https://planetarycomputer.microsoft.com/api/sas/v1/sign?href=...`, `rasterio.open()` abre el producto sinusoidal sin error (`ok: true`, CRS Sinusoidal `R=6371007.181`). *(Nota: en el ítem `A2024061` correspondiente a marzo 2024 sobre el bbox de Centinela el conteo fue 0 px porque el incendio ocurrió en ene–feb 2024, es decir `A2024001`/`A2024032`).*

---

## 3. Otros defectos técnicos en `mcd64a1.py`

1. **Colisión de índices entre tiles MODIS (`line 86`):** `burned_coords_seen.add((int(win.row_off + yy), int(win.col_off + xx)))` usa índices de fila/columna locales del tile sin incluir el identificador del tile (`hXXvYY`). Si un evento cruza dos tiles sinusoidales (ej. `h12v13` y `h13v13`), los píxeles de distinto tile con iguales coordenadas locales colisionan en el `set`.
2. **Ausencia de filtro por día juliano (`arr > 0`):** En MCD64A1, `Burn_Date > 0` indica el día del año (`1..366`) en que ardió el píxel. `mcd64a1.py` no verifica que ese día juliano pertenezca a la ventana temporal del evento (`first_seen_utc` a `last_seen_utc` con margen), lo que en productos mensuales podría atribuir quemas de otra fecha del mismo mes.
3. **Resolución de 500 m (`~21,47 ha/px`):** Incluso funcionando correctamente, MCD64A1 tiene resolución nominal de ~463 m (~21,5 ha/píxel), por lo que no puede detectar ni refutar incendios pequeños (<20–50 ha) y solo resulta útil para eventos medianos y grandes.

---

## 4. Dictamen de madurez de MCD64A1

**Integración rota / no validada (No apta para producción ni validación científica).** Ninguna conclusión de Phase 1.3 puede apoyarse en MCD64A1 mientras el fallo HTTP 403 siga oculto tras `status: "not_detected"`.
