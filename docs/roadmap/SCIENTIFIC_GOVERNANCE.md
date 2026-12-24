# Gobernanza Científica — HUMO (`SCIENTIFIC_GOVERNANCE.md`)

**Principio:** La calidad científica determina qué funcionalidades pueden mostrarse al usuario, nunca al revés.

---

## 1. Taxonomía Epistémica Obligatoria (6 Niveles)

Todo campo, capa o indicador de HUMO debe declararse explícitamente en uno de estos seis niveles:

| Nivel epistémico | Definición | Ejemplos válidos en HUMO | Prohibición de presentación |
|---|---|---|---|
| **1. `observation`** | Medición física directa capturada por sensor o instrumento calibrado. | Brillo `I4/I5`, `FRP` instantáneo FIRMS, reflectancia Sentinel-2 L2A, visibilidad METAR. | Nunca extrapolar como área quemada o exposición poblacional. |
| **2. `inference`** | Agrupación, clasificación o patrón derivado algorítmicamente a partir de observaciones. | `fire_events` (clustering espacio-temporal), `probable_wildfire`, `volcanic_or_persistent_source`. | Nunca etiquetar como "confirmado" sin Nivel 6. |
| **3. `estimation`** | Magnitud física calculada mediante modelo empírico o índice espectral. | `dNBR` / `RdNBR` (severidad), concentración `PM2.5` CAMS, `thermal_envelope_km2`. | Nunca presentar como medición directa in-situ ni `thermal_envelope_km2` como superficie quemada. |
| **4. `simulation`** | Salida de modelo numérico de transporte o propagación sujeto a condiciones iniciales/borde. | Trayectoria de pluma HYSPLIT, advección de humo por viento WRF-SMN. | **Nunca** presentar una trayectoria simulada como humo observado. |
| **5. `prediction`** | Pronóstico futuro o probabilidad calibrada de ocurrencia/peligro con horizonte temporal. | Peligro meteorológico futuro, probabilidad calibrada de ignición/propagación (Fase 5B). | Nunca llamar "probabilidad" a un score heurístico sin calibración ni curva de confiabilidad. |
| **6. `external_confirmation`** | Corroboración independiente proveniente de fuente autoritativa o cicatriz verificada. | `ExternalEvidenceRecord` (SNMF, APN, CONAF/SERNAGEOMIN, perímetro oficial verificado). | Prohibido generar automáticamente sin referencia verificable (`source_agency` + `record_id`). |

---

## 2. Estándar de Metadatos (10 Campos Obligatorios por Indicador)

Ningún indicador nuevo (Fases 2–8) puede pasar el *Scientific Gate* sin registrar en su especificación y en metadatos de API:

1. **Definición:** Qué mide exactamente y en qué unidades.
2. **Fuente:** Proveedor, producto y versión exacta.
3. **Resolución espacial:** Tamaño de píxel, grilla o unidad administrativa.
4. **Resolución temporal:** Frecuencia de muestreo o ventana de agregación.
5. **Método:** Fórmula, algoritmo o modelo aplicado.
6. **Supuestos:** Condiciones que deben cumplirse para que el cálculo sea válido.
7. **Incertidumbre:** Intervalo, error típico o banderas explícitas (`uncertainty_flags`).
8. **Limitaciones:** Casos donde el indicador falla (ej. nubosidad, valles estrechos, oclusión).
9. **Validación:** Resultado cuantitativo frente a referencia independiente (o estado `unverified`).
10. **Versión:** `engine_version` + `config_hash` + fecha de generación.

---

## 3. Reglas de Integridad de Presentación (UI/API)

- Todo resultado negativo o nulo (ej. hipótesis refutada, *kill-test* fallido) se conserva en `DECISION_LOG.md` y en reportes de validación; **prohibido ocultar fallas de modelos**.
- Cualquier mapa público debe mostrar en leyenda la etiqueta de nivel epistémico y advertir explícitamente cuando una capa es `estimation` o `simulation`.
