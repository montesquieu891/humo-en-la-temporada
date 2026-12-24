# Análisis de Sensibilidad Paramétrica (`v1.1.0`) — HUMO Phase 1.2 (`SENSITIVITY_V1_1.md`)

**Evidencia primaria:** [`sensitivity_v1_1.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_2/outputs/sensitivity_v1_1.json).

---

## 1. Barrido sobre Serie Histórica Completa (`17.672` detecciones)

| `base_assoc_km` | `max_gap_hours` | `overpass_gap_min` | Tiempo (s) | Eventos tot. / canónicos | Fusiones | Villarrica (`<=10 km` / no-volcán) | Retención IDs canónicos | Det. que cambian de `evidence_tier` |
|---:|---:|---:|---:|---|---:|---|---:|---:|
| `2.0` | `120` | `30` | 69,46 s | 230 / 165 | 65 | 6 / **0** | 99,30% | 24 |
| **`3.5` (base)** | **`120`** | **`30`** | **67,26 s** | **164 / 142** | **22** | **5 / 0** | **100,00%** | **0** |
| `5.0` | `120` | `30` | 66,99 s | 142 / 136 | 6 | 5 / **0** | 95,77% | 4 |
| `3.5` | `72` | `30` | 56,29 s | 202 / 168 | 34 | 13 / **0** | 100,00% | 17 |
| `3.5` | `120` | `10` | 67,26 s | 164 / 142 | 22 | 5 / **0** | 100,00% | 0 |

---

## 2. Barrido sobre Piloto Multisensor (`1.605` detecciones, 4 fuentes)

| `overpass_gap_minutes` | Eventos canónicos | `overpass_count` | `evidence_tier` |
|---:|---:|---|---|
| `10.0` | 2 | `[86, 81]` | `["probable_wildfire", "probable_wildfire"]` |
| `30.0` | 2 | `[86, 81]` | `["probable_wildfire", "probable_wildfire"]` |
| `60.0` | 2 | `[86, 81]` | `["probable_wildfire", "probable_wildfire"]` |

---

## 3. Conclusiones del Análisis de Sensibilidad

1. **Estabilidad de aislamiento volcánico:** En todas las configuraciones (`2,0–5,0 km`, `72–120 h`, `10–30 min`), **0 eventos** en el entorno de Villarrica se fugaron hacia categorías de incendio (`villarrica_non_volcanic_count == 0`).
2. **Estabilidad de `overpass_gap_minutes`:** Entre `10`, `30` y `60 min`, `0` detecciones cambian de `evidence_tier` en histórico y piloto multisensor (`[86, 81]` pasadas estables).
3. **Estabilidad de clasificación frente a `base_assoc_km` y `max_gap_hours`:** Solo `4` a `24` detecciones de `17.672` (`0,02%–0,14%`) cambian de `evidence_tier` en el rango probado.
4. **Regresión de rendimiento (`VER-007`):** El tiempo de ejecución base pasó de `15,16 s` (`v1.0.0`) a **`67,26 s` (`v1.1.0`)**, un factor de **`4,44×`** causado por el bucle Python por punto en `associator.py:165-172` y `quad_segs=16` en `geo.py`.
