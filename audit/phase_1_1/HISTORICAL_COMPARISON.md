# Comparación Histórica `v1.0.0` vs. `v1.1.0` — HUMO Phase 1.1 (`HISTORICAL_COMPARISON.md`)

**Evidencia primaria:** [`v1_0_vs_v1_1_comparison.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_1/outputs/v1_0_vs_v1_1_comparison.json), [`event_level_diff.csv`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_1/outputs/event_level_diff.csv).

---

## 1. Comparación Cuantitativa Global (Serie Histórica 2023–2026)

| Métrica | `v1.0.0` (Base intacta) | `v1.1.0` (`humo_v1_1_0`) | Diferencia y explicación científica |
|---|---:|---:|---|
| **Detecciones procesadas / únicas** | 17.676 / 17.672 | 17.676 / 17.672 | Sin pérdida de observaciones; los 4 duplicados crudos se filtran igual. |
| **Eventos totales (`fire_events`)** | 158 | 164 | `+6` filas (`+2` canónicos y `+4` `merged` en linaje). |
| **Eventos canónicos (`!= merged`)** | 140 | 142 | Cambio neto `+2`: el gating temporal por detección (`AUD-006`) evita que píxeles apagados antiguos absorban igniciones nuevas cercanas, mientras la consolidación de Villarrica (`15 → 5`) reduce `-10` falsos eventos aislados. |
| **Eventos fusionados (`merged`)** | 18 | 22 | `+4` fusiones registradas en `event_merges` (incluyendo frentes consolidados en Villarrica sin el split rígido `is_static`). |
| **Suma `detection_count` (todas las filas)** | 17.760 (**+88 duplicadas**) | **17.672** (`0` duplicadas) | `AUD-006c` resuelto: filas `merged` reportan `0` owned counts y preservan `pre_merge_detection_count`. |
| **Suma `frp_total_mw` (todas las filas)** | 413.641,02 MW | **412.159,60 MW** | Eliminados `1.481,42 MW` de doble conteo en filas `merged`. |
| **Envolvente térmica total canónica (`km²`)** | 1.756,62 km² | **1.485,25 km²** | `-15,4%`: eliminación del piso artificial `0,375 km` (`AUD-009`) y uso de área equivalente `sqrt(scan*track/pi)`. |
| **Error máx. área polígono vs `thermal_envelope_km2`** | **5,864×** (`586,4%`) | **0,0288%** (`0,000288`) | `AUD-002` resuelto: `MultiPolygon` real sin `ConvexHull`. |
| **Eventos en Villarrica (`<= 10 km`)** | 15 (`5` volcán + **`5` `confirmed_wildfire`** + `5` `single`) | **5** (**5 `volcanic_or_persistent_source`**, `0` incendios) | `AUD-001` resuelto: todas las `381` detecciones del edificio volcánico quedan consolidadas en 5 episodios volcánicos. |
| **Eventos `confirmed_wildfire` sin evidencia externa** | **39** | **0** | `AUD-010` resuelto: `probable_wildfire` (`37`), `suspected_wildfire` (`26`), `thermal_detection` (`71`), `volcanic_or_persistent_source` (`5`), `unclassified` (`2`), `other_thermal_anomaly` (`1`). |

> [!NOTE]
> **Por qué los `event_id` difieren entre `v1.0.0` y `v1.1.0`:** En `v1.1.0`, `canonicalize_satellite("N")` normaliza el identificador satelital a `"SNPP"` antes de calcular `detection_uid` (`AUD-005`), cambiando determinísticamente el sufijo hash de 8 caracteres de `detection_uid` y `event_id`. El archivo [`event_level_diff.csv`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_1/outputs/event_level_diff.csv) traza cada observación y evento entre ambas versiones.

---

## 2. Casos de Estudio Específicos

1. **Artefacto de bucket 10 min (`EVT-20251118-4217S-7142W-41f3c923`):** En `v1.0.0`, 24 detecciones en `1 minuto` (`04:59`–`05:00`) figuraban con `overpass_count = 2` y `confirmed_wildfire`. En `v1.1.0`, pasa a `overpass_count = 1` y `probable_wildfire` (por `nom_high >= 5`, `frp_max < 25`? No: `frp_max = 4.23 MW < 25.0`, por lo que cae correctamente a `suspected_wildfire` bajo `R7_SUSPECTED_WILDFIRE` con `single_overpass_only`!).
2. **Esquel / Trevelin (`EVT-20260220-4317S-7166W-b38d2321` → `EVT-20260220-4317S-7166W-e9bdebdb`):** Conserva exactamente las mismas `26` detecciones, `4` pasadas continuas y `167,80 MW` (`frp_max = 15,02 MW`), pero su etiqueta pasa de `confirmed_wildfire` a **`probable_wildfire`** con `external_confirmation_status = "unverified"` y flag `no_external_wildfire_confirmation`, reflejando honestamente la ausencia de validación externa.
3. **Piloto Multisensor Los Alerces (`v1.0.0-multisensor-pilot` → `v1.1.0-multisensor-pilot`):**
   - `events_canonical` pasa de `3` a **`2`** (`1.605` detecciones conservadas, `0` doble conteo): las `4` detecciones `MODIS_SP` `type=2` cerca de Villa Futalaufquen que en `v1.0.0` formaban un evento espurio `static_or_volcanic` separado se integran ahora correctamente en el frente activo multi-sensor (`probable_wildfire`, `external_confirmation_status = "unverified"`).
   - `max_geom_vs_reported_area_rel_diff` cae a `0,000001` (`0,0001%`).
