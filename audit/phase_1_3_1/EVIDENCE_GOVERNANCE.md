# Gobernanza de evidencia (`v1.3.1`)

**Hallazgo:** IA-006 (High) · **Código:** `humo_platform/engine/evidence_policy.py`, `classifier.py`, `storage/repository.py`, `migrations/004_v1_3_1_evidence_governance.sql`

## 1. Qué cambió

En Phase 1.3 un registro `confirmed` tapaba a cualquier `refuted`, sin dejar rastro. Ahora cada registro declara **qué hipótesis** apoya, **con qué postura** y **con qué respaldo**, y las contradicciones quedan a la vista.

| Dimensión | Valores |
|---|---|
| Hipótesis | `vegetation_fire` · `burned_surface` · `non_wildfire_origin` |
| Postura | `supports` · `refutes` · `inconclusive` · `unverified` |
| Dominio | `documentary` · `satellite` |
| Verificación | `verified_primary_source` · `verified_secondary_source` · `unverified_reference` · `invalid_reference` · `satellite_observation` |

## 2. Reglas

1. Un registro habla de **una** hipótesis.
2. Un documento cuenta solo si cumple todos los requisitos de `EXTERNAL_EVIDENCE_REMEDIATION.md`. Lo que afirme el propio registro no alcanza.
3. El satélite solo habla de `burned_surface`. **No confirma ni refuta un incendio.**
4. Un documento basado únicamente en satélite, o que mezcla campos Sentinel-2, no cuenta (circularidad).
5. Lo favorable no silencia lo desfavorable. Tampoco por mayoría: 20 registros a favor y 1 en contra siguen siendo `conflicting`.

| A favor | En contra | Balance | `external_confirmation_status` | Clase |
|---|---|---|---|---|
| — | — | insuficiente | `unverified` | térmica |
| solo satélite | — | favorable | `burned_area_supported` | térmica |
| documento | — | favorable | `externally_confirmed` | confirmado |
| — | sí | desfavorable | `externally_refuted` | volcánica u otra anomalía |
| sí | sí | contradictorio | `conflicting` | térmica |

**Resolver un conflicto** exige que una persona marque un registro como reemplazado por otro del mismo evento, con motivo. El reemplazo debe ser evidencia utilizable; el registro reemplazado se conserva.

## 3. Trazabilidad

- `classification_rationale.external_evidence_assessment` guarda la regla (`E0`–`E4`), los registros de cada lado, los no contados y por qué.
- `external_evidence_history` conserva cada versión distinta de cada registro, incluidas las 47 filas de `v1.3.0` al actualizar una base.
- La base rechaza por restricción un documento "verificado" sin URL, hash y fecha de consulta, y un registro satelital que intente refutar.

## 4. Flags

`no_burned_area_sentinel2_validation` aparece solo si no hubo observación utilizable. Se agregan `sentinel2_observed_no_scar_above_threshold`, `sentinel2_scar_signal_not_attributable`, `conflicting_external_evidence` y `unverified_external_references_not_counted`. Los registros Sentinel-2 anteriores a `v1.3.1` no activan ninguno.

## 5. Verificación

`tests/test_v1_3_1_evidence_policy.py`: 40 casos, con todas las combinaciones en todos los órdenes. El paquete de evidencia de Phase 1.3 completo, cargado con la política nueva, no confirma ningún evento.

## 6. Limitación abierta

Si un evento con evidencia se fusiona después con otro, la evidencia queda en el evento fusionado y **no pasa al canónico**. Hoy no afecta a ninguno: los 78 eventos con evidencia son canónicos. Ver N-04 en `FINDINGS_REGISTER.md`.
