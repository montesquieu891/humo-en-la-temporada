# Reproducibilidad (`v1.3.1`)

## 1. Resultado

| Comprobación | Resultado |
|---|---|
| Catálogo reconstruido desde CSV crudos | idéntico a `v1.1.1`: 17 672 detecciones, 164 eventos, 142 canónicos, mismos ID, geometrías y vínculos |
| Base nueva frente a base `v1.3.0` actualizada con la migración 004 | mismo estado y clase en todos los eventos |
| Cargar dos veces la evidencia | sin filas nuevas (220 registros, 220 en historial) |
| Reprocesar el historial con la evidencia cargada | estados sin cambios |
| Resultados Sentinel-2 de Phase 1.3 con su código original | 38 de 38 reproducidos |
| Artefactos originales | 202 archivos con el mismo SHA-256; tags y rama de Phase 1.3 sin mover |
| Sello del protocolo | SHA-256 coincide con `outputs/protocol_lock.json` |

La base actualizada difiere solo en un flag informativo de 19 eventos: conserva además las filas Sentinel-2 antiguas, marcadas como no contadas.

## 2. Cambio de estado del catálogo (142 eventos canónicos)

| Estado v1.3.0 → v1.3.1 | Eventos |
|---|---|
| unverified -> unverified | 94 |
| externally_confirmed -> externally_confirmed | 16 |
| externally_confirmed -> burned_area_supported | 7 |
| unverified -> externally_confirmed | 7 |
| unverified -> burned_area_supported | 6 |
| externally_refuted -> externally_refuted | 5 |
| externally_refuted -> unverified | 4 |
| externally_confirmed -> unverified | 2 |
| externally_refuted -> conflicting | 1 |

Total: 23 `externally_confirmed`, 13 `burned_area_supported`, 5 `externally_refuted`, 1 `conflicting`, 100 `unverified`. En `v1.3.0` eran 25, 0, 10, 0 y 107.
**El número de confirmados no es comparable:** antes bastaba una cicatriz o una portada web; ahora hace falta un documento.

## 3. Ubicación

| Qué | Dónde |
|---|---|
| Base aislada | `humo_v1_3_1` (contenedor `humo_postgis`) |
| Base de prueba de actualización | `humo_v1_3_1_upgrade`, copia de `humo_v1_3_0`; puede borrarse |
| Catálogo sin evidencia | `data/platform/derived/v1.3.1/` |
| Catálogo con evidencia | `data/platform/derived/v1.3.1-evidence/` |
| Validación | `data/platform/validation/v1_3_1/` |
| Diagnósticos | `audit/phase_1_3_1/outputs/` |

`humo`, `humo_v1_1_0`, `humo_v1_1_1` y `humo_v1_3_0` solo se leyeron.

## 4. Cómo repetirlo

Desde la raíz, con `PYTHONPATH=.` y `PYTHONIOENCODING=utf-8`. `S` = `audit/phase_1_3_1/scripts`.

```bash
python $S/build_samples.py
python $S/run_satellite.py                          # red: Earth Search y Planetary Computer
python $S/tabulate_satellite.py
python $S/build_evidence_register.py <descargas>    # necesita las copias consultadas (pdf/ y web/)
python $S/build_evidence_bundle.py
python $S/compute_metrics.py
# base vacía + migrations/001 a 004, con HUMO_DATABASE_URL apuntando a ella
python -m humo_platform.cli reconstruct-history
python -m humo_platform.cli attach-external-evidence --file data/platform/validation/v1_3_1/external_evidence_v1_3_1.json
python $S/compare_reproduction.py                   # con HUMO_PG_BASE
python $S/baseline_checksums.py verify
```

## 5. Lo que no se puede repetir solo con el repositorio

- `build_evidence_register.py` necesita las páginas de prensa, que no se guardaron por derechos de autor. El registro resultante y los documentos oficiales sí están.
- El paso satelital depende de catálogos externos que pueden reprocesar escenas. Se guardan los ID exactos.
- No se fijaron versiones de dependencias con un *lockfile*.
