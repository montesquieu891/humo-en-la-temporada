# Phase 8 — Professional Intelligence

| Gate | Estado objetivo | Criterio clave |
|---|---|---|
| **Engineering Gate** | Bloqueante | Aislamiento multi-tenant estricto de AOIs/activos privados y control de acceso API. |
| **Scientific Gate** | Bloqueante | Alertas y reportes de exposición heredan incertidumbre y validación de Phases 1.3–5. |
| **Product Gate** | **Crítico / Bloqueante** | **Demanda B2B/institucional validada (`>=2` pilotos reales en `C2` o `C1`) antes de construir monetización.** |

---

## 1. Objetivo
Desarrollar herramientas profesionales para usuarios registrados y organizaciones (AOIs privados, monitoreo de activos, alertas configurables, reportes comparativos y API profesional).

## 2. Problema que resuelve
Aseguradoras, empresas forestales, energéticas y organismos de protección civil necesitan monitorear sus propios polígonos/trazas y recibir alertas auditables sin construir infraestructura GIS propia.

## 3. Justificación científica
Aplica métricas validadas de proximidad geodésica, dirección de viento (Phase 2), severidad dNBR (Phase 3) y recurrencia histórica (Phase 5A) sobre geometrías específicas del usuario.

## 4. Justificación de producto
Constituye el camino de sostenibilidad económica del proyecto, estrictamente condicionado a demanda real verificada.

## 5. Alcance
Gestión de usuarios/organizaciones, carga segura de AOIs/activos privados (GeoJSON/GPKG), motor de alertas por umbral/viento, comparaciones históricas interanuales, reportes PDF/GeoParquet y API profesional con *rate limiting*.

## 6. Fuera de alcance
Pasarelas de pago o facturación automática hasta validar retención y disposición a pagar en pilotos reales.

## 7. Dependencias
**Phase 7A** + **Phase 4** aprobadas (+ Phases 2, 3, 5A según módulos activados) + **Product Gate `C1/C2` aprobado**.

## 8. Fuentes de datos
Capas validadas de HUMO + polígonos/trazas privados aportados por organizaciones piloto.

## 9. Disponibilidad y licencias
Los activos privados pertenecen exclusivamente a cada organización (*tenant isolation*); datos base siguen sus licencias abiertas originales.

## 10. Arquitectura
Extensión de FastAPI con autenticación (JWT/API Keys), esquema multi-tenant en PostGIS (`org_id` + *Row-Level Security* o aislamiento por consulta) y cola liviana de notificaciones.

## 11. Modelo de datos
Tablas `organizations`, `users`, `private_aois`, `alert_rules`, `alert_deliveries`, `exposure_reports`.

## 12. Componentes que deben desarrollarse
Módulo `humo_platform/pro/` (`auth.py`, `aoi_manager.py`, `alert_engine.py`, `report_generator.py`) + vistas privadas en `humo_web/`.

## 13. Riesgos
Construir funcionalidades B2B complejas sin demanda real; fuga de geometrías privadas entre tenants; fatiga de alertas por falsos positivos térmicos.

## 14. Hipótesis que deben validarse
- H1 (*Kill-Test C2*): Al menos 2 organizaciones (forestal, energética o aseguradora) entregan AOIs reales y usan el sistema durante un piloto completo.

## 15. Experimentos
Piloto controlado de 30–60 días con 2–3 organizaciones reales usando sus polígonos/trazas para medir precisión de alertas y ahorro operativo.

## 16. Tests
Tests de seguridad y aislamiento multi-tenant (imposibilidad de leer AOIs ajenos), disparo determinista de alertas, y *rate limiting* de API.

## 17. Métricas
Tasa de retención en piloto, tasa de falsas alertas por AOI, tiempo desde detección FIRMS hasta notificación.

## 18. Criterios de aceptación
`0` vulnerabilidades de aislamiento entre tenants; `>=2` organizaciones completan piloto con utilidad documentada; **no implementar billing sin evidencia de WTP**.

## 19. Entregables
Módulo `humo_platform/pro/`, endpoints autenticados, reporte de piloto `PRO_PILOT_VALIDATION.md`.

## 20. Criterios de detención
Si `C1/C2` arroja `0` pilotos dispuestos a probar/pagar → **cancelar Phase 8** y operar HUMO exclusivamente como plataforma abierta (Phase 7 + Phase 9).

## 21. Estimación de esfuerzo
4–6 semanas (solo tras aprobar `C1/C2`).

## 22. Dependencias de fases posteriores
Alimenta **Phase 9** (operación productiva multi-usuario).
