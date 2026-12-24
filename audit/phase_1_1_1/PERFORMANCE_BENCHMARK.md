# Benchmark de Rendimiento (`PERFORMANCE_BENCHMARK.md`)

**Evidencia primaria:** [`benchmark_v1_1_1.json`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1_1_1/outputs/benchmark_v1_1_1.json).  
**Dataset:** `17.672` detecciones históricas de Patagonia (`data/platform/derived/v1.1.0/detections.parquet`).  
**Metodología:** 3 ejecuciones consecutivas de `associate_detections()` en el mismo hardware; `v1.1.0` ejecutado en subproceso aislado (`cwd=tmp_dir` extraído desde `git archive v1.1.0 humo_platform`, verificando `imported_from` en `C:\Temp\...\humo_platform\__init__.py`).

---

## 1. Comparativa `v1.0.0` vs. `v1.1.0` vs. `v1.1.1`

| Versión | Corridas (s) | Mediana (s) | Mínimo (s) | Speedup vs `v1.1.0` | Ratio vs `v1.0.0` |
|---|---|---:|---:|---:|---:|
| **`v1.0.0`** (referencia Phase 1.2) | — | **15,16 s** | — | — | `1,000×` |
| **`v1.1.0`** (tag `ad6325d`) | `61,8652 / 61,0979 / 61,1560` | **61,1560 s** | `61,0979 s` | `1,00×` | `4,034×` |
| **`v1.1.1`** (candidato) | `5,5808 / 5,5364 / 5,4744` | **5,5364 s** | `5,4744 s` | **`11,05×`** | **`0,365×` (`2,74×` más rápido)** |

---

## 2. Perfilado Interno (`v1.1.1`, 1 corrida instrumentada con `cProfile`)

- `associator.py:associate_detections` (total instrumentado): `7,6734 s`
  - `geo.py:compute_thermal_envelope`: `2,6488 s` (incluye `ops.py:unary_union`: `2,0903 s` con `quad_segs=16` sin pérdida geométrica)
  - `associator.py:min_distance_within_gap`: `2,2298 s`
  - `classifier.py:classify_event_evidence`: `0,9549 s`

---

## 3. Verificación de Equivalencia Semántica (`v1.1.0` vs. `v1.1.1` en histórico)

- Eventos canónicos: `142` (`v1.1.0`) == `142` (`v1.1.1`), `142/142` IDs comunes.
- `exact_link_tuples_equal`: **`true`** (`0` diferencias en `(detection_uid, initial_event_id, current_event_id)`).
- `max_thermal_envelope_km2_rel_diff`: **`0.0`** (preservado exactamente `quad_segs=16`).
- `evidence_tier_diffs`: **`[]`** (`0` cambios en las 17.672 detecciones históricas).
- Conservación total: `total_owned_detections_v111 == 17.672`, `total_owned_frp_v111 == 412.159,6 MW`.
