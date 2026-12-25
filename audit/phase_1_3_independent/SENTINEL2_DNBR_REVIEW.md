# HUMO Phase 1.3 — Auditoría Técnica de Sentinel-2 L2A y Metodología dNBR (`SENTINEL2_DNBR_REVIEW.md`)

**Auditoría científica independiente — Fecha:** 2026-12-25  
**Código auditado:** [s2_dnbr.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/validation/s2_dnbr.py)  
**Script de reproducción independiente:** [audit_s2_dnbr_repro.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3_independent/scripts/audit_s2_dnbr_repro.py)  
**Salida reproducible:** [s2_dnbr_audit.json](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_3_independent/outputs/s2_dnbr_audit.json)

---

## 1. Hallazgo Crítico: Reflectancia Negativa por Offset `-0.1` sin Clamping (`PB 05.x`)

En [s2_dnbr.py](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/humo_platform/validation/s2_dnbr.py#L105-L109), las escenas Sentinel-2 L2A Processing Baseline `05.x` de Earth Search AWS tienen `scale = 0.0001` y `offset = -0.1` en `nir08` y `swir22`. El código calcula:

```python
nir = nir_raw * s_nir + o_nir
swir = swir_raw * s_swir + o_swir
valid = np.isin(scl, [4, 5, 7]) & (nir_raw > 0) & (swir_raw > 0) & ((nir + swir) > 1e-4)
nbr = np.where(valid, (nir - swir) / np.where((nir + swir) > 1e-4, nir + swir, 1.0), np.nan)
```

Al no acotar ni filtrar `nir > 0` y `swir > 0` tras aplicar `offset = -0.1`, cualquier píxel oscuro, sombreado topográfico o cicatriz muy oscura con `0 < DN < 1000` produce **reflectancia negativa** (`< 0`). Cuando `nir` y `swir` tienen signos opuestos y `nir + swir` es cercano a `+1e-4`, el cociente `(nir - swir) / (nir + swir)` **explota fuera del rango físico `[-1, +1]` del NBR**, generando valores `|dNBR| >> 2,0` (físicamente imposibles).

### Evidencia cuantitativa sobre los 38 eventos ([s2_dnbr_evidence.json](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/data/platform/validation/v1_3/s2_dnbr_evidence.json))

| Anomalía física en `s2_dnbr_evidence.json` | Eventos afectados |
|---|---:|
| `|dnbr_p95| > 2.0` (fuera de rango teórico `[-2, +2]`) | **9 / 38** (hasta `5.698` en `EVT-20240205-4115S-7168W-f1101203`) |
| `|dnbr_p90| > 2.0` | **6 / 38** (hasta `3.1318`) |
| `dnbr_bg_median < -0.15` (anillo de control distorsionado) | **11 / 38** (hasta `-0.605` en Esquel/Trevelin) |
| Confirmados como `wildfire` con `dnbr_p90 <= 0.0` | **2 / 25** (`EVT-20260110-4233S-7181W-0db19b30` con `-0.0192`, `EVT-20240225-4183S-7122W-51052303` con `-0.0786`) |

---

## 2. Reproducción en vivo de 3 casos diagnósticos (Earth Search AWS)

### Caso A — Esquel / Trevelin (`EVT-20260220-4317S-7166W-e9bdebdb`, reportado `30,92 ha`)
- **Escenas usadas:** Pre `S2C_18GYT_20260119_0_L2A` (`offset = -0.1`) y Post `S2B_18GYT_20260404_0_L2A` (`offset = -0.1`), 43 días después del evento (`2026-02-20`).
- **Reproducción exacta sin clamping:** `eval_pixels = 7.480`, `dnbr_bg_median = -0.605`, `dnbr_p90 = 0.3427`, `dnbr_p95 = 1.6565`, `s2_burned_area_ha = 30.92 ha` (coincidencia exacta con el informe).
- **Evidencia de corrupción numérica:** En el chip, `240.536` píxeles pre-incendio y `220.332` píxeles post-incendio tuvieron `swir < 0`, produciendo `240.476` píxeles pre y `221.039` píxeles post con `|NBR| > 1.0`. Dentro de los `7.480` píxeles de evaluación, `dnbr_min = -680.8596`, `dnbr_max = +148.844`, y el **34,59 % de los píxeles (`frac_abs_dnbr_gt_2 = 0.3459`) tienen `|dNBR| > 2.0`**.
- **Recálculo con reflectancias físicamente válidas (`clip [0,1]` y `nir > 0, swir > 0`):** Los píxeles válidos de evaluación caen de `7.480` a `1.002`, `dnbr_bg_median` pasa de `-0.605` a `-0.2154`, y la superficie `s2_burned_area_ha` cae casi a un tercio: **de `30,92 ha` a `11,40 ha`** (`s2_scar_ha_low_plus` cae de `35,00 ha` a `13,84 ha`). Además, la cobertura válida de la envolvente es solo **55,97 %**.

### Caso B — `EVT-20240225-4183S-7122W-51052303` (`unclassified`, reportado `confirmed` con `1,36 ha`)
- **Reproducción sin clamping:** `dnbr_p90 = -0.0786`, `dnbr_p95 = -0.0434`, `dnbr_bg_median = -0.2027`, `s2_burned_area_ha = 1.36 ha`.
- **Mecanismo del falso positivo de confirmación:** El `90 %` de la ventana tiene `dNBR <= -0.0786` (enfriamiento/humedad o cambio fenológico inverso), pero como `dnbr_bg_median = -0.2027` es artificialmente negativo, basta un puñado de píxeles ruidosos (`1,36 ha` sobre `~78,5 ha` del buffer de 500 m) para superar el umbral `>= 1.0 ha`.
- **Recálculo con reflectancias válidas (`clip [0,1]`):** `s2_burned_area_ha` cae a **`0,72 ha`** (`< 1,0 ha`) y `s2_scar_ha_low_plus` a **`0,96 ha`** (`< 2,0 ha`). Con datos físicamente válidos, este evento **pierde la confirmación Sentinel-2** y pasa a `inconclusive` / `refuted`.

### Caso C — Arroyo Centinela (`EVT-20240126-4280S-7162W-cef0c04d`, `5.971 ha` oficial vs. `176,92 ha` S2)
- **Reproducción sin clamping:** `dnbr_p95 = 2.2111` (`dnbr_max = 28.7773`, `6,84 %` con `|dNBR| > 2`), `s2_burned_area_ha = 176.92 ha`.
- **Recálculo con reflectancias válidas (`clip [0,1]`):** `s2_burned_area_ha = 132.94 ha`, con `98,8 %` de cobertura de píxeles válidos en la envolvente. El factor de discrepancia frente a las `5.971 ha` oficiales se debe principalmente a que la envolvente térmica `v1.1.1` del evento cubre `5.949,24 ha`, pero la escena post-incendio `S2A_19GCN_20240219_0_L2A` (solo 4 días después del último avistamiento `2024-02-15`) y el criterio estricto `dnbr >= 0.27` + máscara SCL `4/5/7` (que excluye zonas con humo residual o sombras) subestiman severamente el perímetro real en terreno cordillerano, o bien el incendio continuó/se asoció parcialmente fuera del recorte MGRS/fechas.

---

## 3. Otras debilidades metodológicas en `s2_dnbr.py`

1. **Ordenamiento por nubosidad global sin proximidad temporal (`line 40`):** `_search_s2_items` ordena exclusivamente por `eo:cloud_cover` ascendente en una ventana de 45 días. En Esquel/Trevelin (`2026-02-20`), seleccionó `2026-04-04` (43 días después, ya en otoño andino), mezclando senescencia estacional y sombras solares bajas con señal de fuego.
2. **Resolución efectiva variable (`max_dim = 768`):** Eventos pequeños se muestrean a 10 m (`0,01 ha/px`) y eventos grandes a >25–30 m (`0,04–0,09 ha/px`), aplicando `Resampling.bilinear` a `nir08`/`swir22` y `Resampling.nearest` a `scl`.
3. **Buffer mínimo de 500 m (`~78,5 ha`):** Para eventos de 1–2 detecciones, evalúa un círculo de 500 m de radio (`78,54 ha`). En un área tan grande respecto a una quema puntual, 1,0 ha de cambio agrícola, cosecha, desmonte o sombra en el buffer puede disparar `status = "confirmed"`.
4. **Cicatriz spectral != incendio:** El umbral fijo (`dnbr >= 0.27` y `dnbr - bg >= 0.15`) sin análisis de fenología, pendiente/iluminación ni validación cruzada no distingue por sí solo incendios de cosechas, secado estival o sombras topográficas con offset corrupto.

---

## 4. Auditoría de la relación Envolvente Térmica vs. Superficie S2

El informe de Phase 1.3 declara una relación `1,414×` a `33,627×`. Al recalcular sobre los 28 registros de `envelope_vs_s2_area_ratios` en [validation_metrics.json](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/data/platform/validation/v1_3/validation_metrics.json#L101-L260):
- **Rango real completo (28 eventos):** **`1,414×` a `62,442×`** (máximo en `EVT-20251001-4110S-7113W-565b995f`, `env = 32,47 ha` vs `s2 = 0,52 ha`).
- **Rango filtrado solo a `wildfire` (23 eventos):** **`1,414×` a `37,309×`** (tampoco coincide exactamente con `33,627×`).
- La cifra `33,627×` corresponde únicamente a `EVT-20240126-4280S-7162W-cef0c04d` dentro de `probable_wildfire_ge10`, por lo que el rango citado en el informe **omite las razones de hasta `62,442×` presentes en su propio JSON**.
