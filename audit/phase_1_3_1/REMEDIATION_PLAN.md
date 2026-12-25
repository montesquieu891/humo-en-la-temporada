# HUMO Phase 1.3.1 — Plan de remediación y protocolo de evaluación (`REMEDIATION_PLAN.md`)

**Rama:** `phase-1-3-1/scientific-remediation` (desde `0928894`) · **Versión:** `v1.3.1` · **Dictamen vigente de Phase 1.3:** `FAIL`

Las secciones 3 a 6 se escribieron **antes** de recalcular Sentinel-2, MCD64A1 o métricas. Su SHA-256 y la hora están en
`outputs/protocol_lock.json`.

**Límite de esta preinscripción:** quien la escribe ya conocía los resultados de Phase 1.3 y de su auditoría para los 38
eventos. Para `original_sample` el protocolo es, por lo tanto, *posterior a los datos* y todo lo que salga de ahí es
**exploratorio**. Solo `prospective_validation_sample` (eventos cuyo resultado S2/MCD64A1 no se había calculado) admite
lectura confirmatoria. El sello es un hash local sin sello de tiempo de un tercero.

---

## 1. Estado inicial

- `HEAD` = `0928894` (`phase-1-3/external-validation`); tags `v1.1.0` = `ad6325d`, `v1.1.1` = `55ce5b9`.
- Único cambio pendiente: `audit/phase_1_3_independent/` sin versionar. No se modifica.
- 202 artefactos con SHA-256 en `outputs/baseline_checksums.json`; se vuelven a verificar al final.
- Suite de partida: 39 pasan, 4 se omiten (falta `HUMO_TEST_POSTGIS_URL`).

## 2. Orden de trabajo

| # | Trabajo | Hallazgos |
|---|---|---|
| 1 | Radiometría, máscaras, grilla y selección de escenas Sentinel-2 | IA-001, IA-007, IA-008 |
| 2 | Acceso, estados y lectura de MCD64A1 | IA-002 |
| 3 | Verificación registro por registro de la evidencia institucional | IA-004 |
| 4 | Gobernanza de evidencia y contradicciones | IA-006 |
| 5 | Métricas y muestra | IA-003, IA-005, IA-009 |
| 6 | Base aislada, exportación versionada, tests, comparación | IA-010 |

Todo resultado nuevo va a `data/platform/validation/v1_3_1/`, `data/platform/derived/v1.3.1/`, la base `humo_v1_3_1` y
`audit/phase_1_3_1/`.

<!-- PROTOCOL-BEGIN -->
## 3. Protocolo de evidencia satelital

### 3.1 Radiometría
- El offset se decide por **evidencia en los píxeles**, no por el flag de STAC. Se compara contra el producto original.
- Reflectancia = `DN × 0,0001` si el COG ya trae el offset; `DN × 0,0001 − 0,1` si no. Si no puede decidirse, la escena no se usa.
- Sin `clip`. Son **inválidos**: `DN = 0` (sin dato); `DN ≤ 1` en un COG con offset aplicado (valor censurado: reflectancia
  original ≤ 0); reflectancia ≤ 0 o > 1,0 en B8A o B12 (el NBR deja de estar acotado, o hay saturación/brillo especular). Se cuentan por separado.
- Con ambas reflectancias en (0, 1], NBR ∈ (−1, 1) y dNBR ∈ (−2, 2) por construcción. Se verifica en cada evento.

### 3.2 Escenas y grilla
- Grilla única UTM de 20 m (resolución nativa de B8A, B12 y SCL), vecino más cercano. Sin submuestreo.
- Ventanas: 45 días antes de la primera detección y 45 después de la última (iguales a Phase 1.3).
- Se elige la escena **más cercana en el tiempo** con ≥ 60 % de píxeles válidos dentro de la envolvente y ≥ 40 % en el anillo.
- Máscara principal SCL {4, 5, 7}. Sensibilidad: {4, 5} y {2, 4, 5, 7}.
- Se evalúa la envolvente térmica, sin el agregado de 500 m de Phase 1.3 (queda como sensibilidad).
- Anillo de control 2–4 km, excluyendo todo píxel a < 1 km de cualquier detección FIRMS del catálogo dentro del período entre escenas.

### 3.3 Regla de decisión
Los umbrales de Phase 1.3 **no se cambian** (dNBR ≥ 0,27 con contraste ≥ 0,15 y ≥ 1 ha; o dNBR ≥ 0,10 con contraste ≥ 0,12,
≥ 2 ha, p90 ≥ 0,20 y p90 − fondo ≥ 0,15). Se agregan condiciones que solo pueden restar confirmaciones:

1. La fracción de cicatriz en la envolvente es ≥ 3 veces la del anillo.
2. **Placebo espacial:** la misma geometría trasladada a posiciones sin detecciones dentro del recorte. Con ≥ 19 placebos
   válidos se exige p ≤ 0,05, con p = (1 + n.º de placebos con fracción ≥ la observada)/(1 + n). Con menos, se exige fracción ≥ 10 %.
3. Si ≥ 50 % de la cicatriz cae a ≤ 375 m de detecciones de **otro** evento dentro del período entre escenas, la atribución es ambigua.

Estados: `burn_scar_detected` (1–3 cumplidas) → `supports` la hipótesis *superficie quemada*;
`burn_scar_ambiguous_attribution`, `no_scar_detected`, `insufficient_clear_observations`, `radiometry_unresolved`, `access_error`
→ `inconclusive`. **Sentinel-2 nunca refuta un incendio.**

### 3.4 MCD64A1
- `Burn_Date` compatible: entre 8 días antes de la primera detección y 8 después de la última, dentro de la envolvente + 463 m.
- Estados: `no_items_found`, `asset_access_denied`, `network_error`, `invalid_asset`, `no_burned_area_detected`,
  `burn_area_detected`, `inconclusive`. Solo `burn_area_detected` aporta evidencia (`supports`); el resto es `inconclusive`.
- No se exige coincidencia con Sentinel-2.

## 4. Etiquetas de referencia y denominadores

- **Unidad:** evento canónico del catálogo; **unidad de independencia:** sitio (componentes conexos de centroides a ≤ 5 km). Sensibilidad 2 y 10 km.
- **Etiqueta documental** (`fire`, `non_fire`): solo de registros `verified_primary_source` o `verified_secondary_source` con
  correspondencia temporal y espacial. Es la única etiqueta con la que se calcula *precisión*.
- **Señal satelital de superficie quemada:** apoya la existencia de superficie quemada. No es etiqueta de incendio forestal
  (no distingue causa) y se informa como **tasa de corroboración**, no como precisión.
- `inconclusive`, `unverified` y `conflicting` nunca entran como acierto ni como error: se informan y se acotan (peor y mejor caso).

## 5. Métricas

| Métrica | Numerador / denominador | Carácter |
|---|---|---|
| Cobertura de validación | eventos con observación concluyente / eventos de la muestra | principal |
| Corroboración satelital por clase | `burn_scar_detected` o `burn_area_detected` / eventos **con observación utilizable** | principal en `prospective`; exploratoria en `original` |
| Precisión documental de `probable`+`suspected` | `fire` / (`fire` + `non_fire`) | exploratoria, condicionada a existir documento |
| Cotas de precisión | mejor y peor caso de los no verificables | exploratoria |
| Sensibilidad, especificidad, FNR, FPR, F1 | — | **no calculables:** no hay universo de incendios de referencia ni negativos |

Intervalos: Wilson 95 % con eventos y **bootstrap por sitio** (2.000 réplicas, semilla 131); en `prospective`, estimador
ponderado por probabilidad de inclusión. Con < 5 sitios no se informa intervalo por bootstrap. Con proporción 0 o 1 el bootstrap
es degenerado y se usa Wilson con n = número de sitios.
**No hay umbral de aprobación** para ninguna métrica: esta fase no aprueba hipótesis.

H1, H2 y H3 pasan a análisis exploratorios. No se usa el corte de 6 km.

## 6. Muestra prospectiva

- **Marco:** eventos canónicos de `v1.1.1` que no están en los 38 originales.
- **Estratos:** clase térmica (`probable`, `suspected`, `thermal_detection`, resto) × distancia a localidad (≤ 5 km, > 5 km).
- **Asignación:** 40 eventos; mínimo 3 por estrato (o todos si hay menos) y el resto proporcional al tamaño.
- **Selección:** aleatoria simple sin reposición dentro del estrato, semilla 20261225. Probabilidad de inclusión registrada.
- Los eventos no elegidos quedan **sin mirar**, reservados para la segunda auditoría.
- No se reemplaza ningún evento sorteado por falta de imágenes.
<!-- PROTOCOL-END -->
