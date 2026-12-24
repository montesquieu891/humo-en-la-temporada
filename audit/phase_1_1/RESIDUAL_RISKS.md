# Riesgos Residuales y Limitaciones Abiertas — HUMO Phase 1.1 (`RESIDUAL_RISKS.md`)

Aunque los defectos de ingeniería y consistencia interna identificados en `AUD-001` a `AUD-015` fueron corregidos en `v1.1.0`, persisten limitaciones científicas y operativas que deben mantenerse explícitas antes y durante Phase 2:

1. **Ausencia de ground truth externo en el repositorio (Riesgo Alto / Limitación de datos):**
   - Ninguno de los `142` eventos canónicos históricos de `v1.1.0` cuenta aún con verificación manual ejecutada contra SNMF, APN, CONAF/SERNAGEOMIN o Sentinel-2 dNBR (`external_confirmation_status = "unverified"`).
   - Por rigor estadístico, **siguen sin poder calcularse** *precision*, *recall*, *F1* ni *accuracy*.
   - **Mitigación:** Ejecutar [`audit/phase_1/VALIDATION_PROTOCOL.md`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/audit/phase_1/VALIDATION_PROTOCOL.md) sobre la muestra estratificada de 16 eventos.

2. **Fuentes térmicas estáticas no catalogadas (quemas agrícolas, basurales, industrias):**
   - El catálogo de referencia actual (`reference_sources.py`) cubre 8 volcanes andinos. Quemas recurrentes periurbanas (ej. cercanías de Bariloche o Dina Huapi) o basurales no marcados como `type=2` por FIRMS seguirán clasificándose como `suspected_wildfire` o `probable_wildfire` si persisten en ≥2 pasadas, hasta integrar capas de uso de suelo / catastro industrial.

3. **Aproximación circular de huella en ángulos off-nadir:**
   - El radio equivalente `sqrt((scan * track) / pi)` corrige la inflación de `3,12×` en VIIRS nadir y conserva el área exacta del píxel (`scan * track`), pero sigue representando píxeles rectangulares/ovalados off-nadir como círculos isotrópicos.

4. **Sensibilidad del clustering a `max_gap_hours` (`120 h`) y *single-linkage*:**
   - El gating por detección (`AUD-006`) evita que píxeles apagados antiguos absorban nuevas igniciones, pero el encadenamiento espacial paso-a-paso dentro de `120 h` (`3,5 km`) sigue siendo sensible a tormentas de chispas o múltiples focos simultáneos en valles paralelos.

5. **Dependencia de `frp_total_mw` respecto al número de satélites ingeridos:**
   - Aunque `v1.1.0` incorpora `frp_max_overpass_sum_mw` (potencia radiativa pico en una única pasada), `frp_total_mw` sigue siendo la suma de FRP instantáneo a lo largo de todas las pasadas/sensores y no debe interpretarse como energía radiativa total (FRE) ni como tamaño del incendio.

6. **Reprocesamiento SP con desplazamiento espacial `>= 0,00001°`:**
   - Si el proveedor reprocesa una detección desplazando su latitud/longitud `>= ~1,1 m`, el `detection_uid` cambia y se inserta una nueva detección (aunque la reconciliación NRT↔SP sí es tolerante en distancia).
