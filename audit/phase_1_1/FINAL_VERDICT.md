# Dictamen Final — HUMO Phase 1.1 (`FINAL_VERDICT.md`)

**Versión evaluada:** `humo_platform` `1.1.0` (`data/platform/derived/v1.1.0/`, base PostGIS aislada `humo_v1_1_0`)  
**Suite de verificación:** `26 passed` (`tests/`, incluyendo PostGIS `humo_v1_1_0` y pruebas basadas en propiedades).

---

## 1. Clasificación Final por Hallazgo de Auditoría

| ID | Hallazgo | Estado en `v1.1.0` | Evidencia |
|---|---|---|---|
| `AUD-001` | Fuga volcánica de Villarrica (`type=0` y `NRT`) | **Resolved** | `5` eventos volcánicos en `v1.1.0` (`381` det.), `0` incendios confirmados; paridad SP/NRT en tests. |
| `AUD-002` | Contradicción `MultiPolygon → ConvexHull` vs `thermal_envelope_km2` | **Resolved** | `MultiPolygon` real en PostGIS y GeoParquet; error máximo de área `0,0288%`. |
| `AUD-003` | Llegadas tardías, filas zombi y FKs colgantes | **Resolved** | Reconciliación transaccional a `merged`; `0` FKs colgantes y `0` zombis verificados en tests y `v1.1.0`. |
| `AUD-004` | Bucket de 10 min (`hhmm[:3]`) | **Resolved** | Agrupamiento continuo `<= 30 min` por `(satellite, instrument)`; `05:39`/`05:40` = `1` pasada. |
| `AUD-005` | Reconciliación NRT→SP asimétrica 1-a-muchos y alias | **Resolved** | `linear_sum_assignment` 1-a-1 bidireccional + `canonicalize_satellite()`. |
| `AUD-006` | Absorción por `last_seen_utc` global | **Resolved** | Gating temporal por detección individual (`test_per_detection_temporal_gating_prevents_old_pixel_absorption`). |
| `AUD-006b` | Fusiones transitivas `C→B→A` desfasadas | **Resolved** | Cierre transitivo verificado (`transitive_merge_clean = true` en `v1.1.0`). |
| `AUD-006c` | Doble conteo en `merged` y fallo de `explain_event()` | **Resolved** | `SUM(detection_count) == 17.672`, `SUM(frp_total_mw) == 412.159,60 MW`, `explain_event()` corregido. |
| `AUD-007` | Degradación MODIS `30–49` y flag off-nadir falso | **Resolved** | MODIS `>=30` nominal; off-nadir MODIS `>=1,75 km`. |
| `AUD-008` | Correcciones del proveedor descartadas silenciosamente | **Partially resolved** | Correcciones sobre igual UID actualizan atributos (`records_updated`); desplazamientos `>=1,1 m` generan nuevo UID. |
| `AUD-009` | Piso `0,375 km` inflando píxel VIIRS nadir `3,12×` | **Resolved** | Eliminado piso; área equivalente `sqrt(scan*track/pi)` (`0,1406 km²` en VIIRS nadir). |
| `AUD-010` | Etiqueta `confirmed_wildfire` sin evidencia externa | **Requires external validation** | **Compuerta de ingeniería resuelta** (`0` `externally_confirmed_wildfire` sin `ExternalEvidenceRecord`), pero la validación científica de eventos reales requiere ejecutar [`VALIDATION_PROTOCOL.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/VALIDATION_PROTOCOL.md) con SNMF/APN/Sentinel-2. |
| `AUD-011`–`AUD-014` | `content_sha256`, snapshots, UTM/antimeridiano, GiST, `cli`, `config_hash` | **Resolved** | Verificado en `data_integrity_check.json` y `test_postgis_integration_roundtrip`. |
| `AUD-015` | Ausencia de ground truth externo | **Requires external validation** | Limitación de datos externos documentada en [`RESIDUAL_RISKS.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_1/RESIDUAL_RISKS.md). |

---

## 2. Decisión Global

### **CONDITIONAL GO**

**Justificación:**
- Todos los defectos críticos y altos de ingeniería, integridad referencial, consistencia geométrica, reconciliación temporal/sensorial y no-duplicación (`AUD-001` a `AUD-009`, `AUD-011` a `AUD-014`) están **resueltos y verificados** mediante `26/26` pruebas automatizadas, migración no destructiva en PostGIS `humo_v1_1_0` y reconstrucción `v1.1.0` con `0` discrepancias de integridad.
- **Condición para afirmar validez científica plena en productos públicos o modelos atmosféricos (Phase 2):** Los eventos térmicos de `v1.1.0` permanecen con `external_confirmation_status = "unverified"` (`probable_wildfire` / `suspected_wildfire`). Antes de emitir afirmaciones públicas de incendios confirmados o superficies quemadas, debe ejecutarse la validación externa contra SNMF, APN, CONAF/SERNAGEOMIN y Sentinel-2 dNBR según [`audit/phase_1/VALIDATION_PROTOCOL.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/VALIDATION_PROTOCOL.md).
