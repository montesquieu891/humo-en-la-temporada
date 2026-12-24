# Marco de Validación y Sistema de Gates — HUMO (`VALIDATION_FRAMEWORK.md`)

---

## 1. Los Tres Gates Obligatorios

Cada fase del roadmap debe aprobar explícitamente tres dimensiones independientes antes de habilitar fases dependientes o exposición pública:

| Gate | Qué verifica | Criterio de rechazo (Bloqueante) |
|---|---|---|
| **1. Engineering Gate** | Integridad referencial y topológica, reproducibilidad (`content_sha256`), cobertura de tests unitarios/regresión/propiedades, rendimiento, seguridad (redacción de secretos) y observabilidad. | Fallo de integridad de datos, duplicación de métricas, ausencia de tests de regresión o fugas de secretos. |
| **2. Scientific Gate** | Hipótesis explícitas y falsables, calidad documentada de fuentes, validación contra referencia independiente, métricas adecuadas al problema, cuantificación de incertidumbre, evaluación de generalización espacio-temporal y límites de interpretación. | Etiquetas de confirmación sin evidencia externa, sobreajuste espacial, o modelos que no superan baselines simples. |
| **3. Product Gate** | Utilidad real para usuarios objetivo, claridad epistémica en UI/API (sin presentar estimaciones/simulaciones como observaciones), demanda validada (*Mom Test* `C1/C2`) y viabilidad operativa. | Construir UI/monetización sin demanda validada o presentar envolventes/trayectorias de forma engañosa. |

### Política de Avance Parcial
- Una fase puede aprobar el **Engineering Gate** sin aprobar el **Scientific Gate** (como ocurrió en Phase 1.1 `v1.1.0`). En ese estado **no puede exponerse públicamente como verdad científica ni alimentar modelos posteriores**.
- Pueden avanzar en paralelo ramas independientes (ej. Phase 3 y Phase 4 tras Phase 1.3) únicamente cuando todas las dependencias aguas arriba hayan aprobado sus gates bloqueantes.

---

## 2. Ciclo Operativo Obligatorio por Fase (Gobernanza)

### Antes de iniciar cada fase:
1. Verificar que todas las dependencias aguas arriba aprobaron sus gates.
2. Registrar el estado actual del repositorio (Git, BD, derivados).
3. Aprobar el plan específico basado en `docs/roadmap/phases/PHASE_XX.md`.
4. Identificar riesgos y *kill-tests*.
5. Fijar criterios de aceptación cuantitativos antes de correr experimentos.
6. Ejecutar exclusivamente el alcance aprobado (sin *scope creep*).

### Al finalizar cada fase:
1. Ejecutar suite completa de tests automatizados.
2. Ejecutar experimentos definidos y guardar salidas reproducibles.
3. Generar documentación técnica y actualizar `DECISION_LOG.md`.
4. Comparar resultados contra la versión anterior y contra baselines.
5. Evaluar explícitamente **Engineering Gate**, **Scientific Gate** y **Product Gate**.
6. Registrar resultados negativos o refutaciones (prohibido ocultarlos).
7. Solicitar autorización explícita antes de abrir la siguiente fase.

---

## 3. *Kill-Tests* Pre-registrados de Alto Impacto

- **Kill-Test S1 (Phase 2):** CAMS + WRF-SMN debe superar al baseline de distancia Haversine en `>= 0,15` puntos de AUC-ROC (alcanzando `AUC >= 0,75`) prediciendo visibilidad reducida por humo en METAR `SAZS`/`SAVE`. Si falla → descartar proxy CAMS regional y restringirse a trayectorias HYSPLIT + estaciones.
- **Kill-Test S2 (Phase 3):** dNBR Sentinel-2 automatizado debe lograr `error de superficie <= 15%` e `IoU >= 0,75` contra perímetros oficiales. Si la nubosidad patagónica impide escenas limpias `<30 días` → exigir integración SAR (Sentinel-1/SAOCOM) antes de productivizar.
- **Kill-Test C1/C2 (Phases 7–8):** Entrevistas *Mom Test* (`>=5/8` sector público en C1; `>=2` pilotos B2B con polígonos reales en C2). Si C2 falla → descartar monetización B2B y mantener HUMO como bien público abierto.
