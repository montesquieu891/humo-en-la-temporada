# Remediación estadística (`v1.3.1`)

**Hallazgos:** IA-003 (High), IA-005 (High) · **Código:** `humo_platform/validation/metrics.py` · **Datos:** `validation_metrics_v1_3_1.json`, `event_results_v1_3_1.csv`

## 1. Conclusión

- **La muestra original daba una imagen demasiado buena.** La corroboración satelital es 65,7 % en los 38 eventos elegidos a mano y 21,1 % en la muestra aleatoria del resto.
- La precisión de 87 % de Phase 1.3 **no queda validada**. El 88,2 % actual (15 de 17) se parece por casualidad: usa otra evidencia, y 8 de los 25 eventos predichos no tienen etiqueta. Contándolos, el valor real está entre 60 % y 92 %.
- En la muestra aleatoria hay 5 aciertos sobre 5 con documento, pero 13 de 18 sin etiqueta: las cotas van de 27,8 % a 100 %. **No alcanza para estimar la precisión.**
- Sensibilidad, especificidad, FPR, FNR y F1 **no se calculan**: faltan los denominadores.

## 2. Métricas principales

| Muestra | Métrica | k/n | Sitios | Estimación | IC 95 % por sitio |
|---|---|---|---|---|---|
| original (38) | Cobertura: observación concluyente | 30/38 | 28 | 79,0 % | 66,7–93,3 % |
| original (38) | Cobertura: Sentinel-2 utilizable | 33/38 | 28 | 86,8 % | 64,3–100,0 % |
| original (38) | Cobertura: MCD64A1 legible | 33/38 | 28 | 86,8 % | 72,0–100,0 % |
| original (38) | Cobertura: documento verificado | 23/38 | 28 | 60,5 % | 45,0–75,0 % |
| original (38) | Corroboración satelital (S2 o MCD) | 23/35 | 28 | 65,7 % | 45,6–89,3 % |
| original (38) | Corroboración solo Sentinel-2 | 23/33 | 27 | 69,7 % | 48,6–92,6 % |
| original (38) | Precisión documental, probable + suspected | 15/17 | 15 | 88,2 % | 66,7–100,0 % |
| prospectiva (40) | Cobertura: observación concluyente | 11/40 | 29 | 24,6 % | 11,7–39,1 % |
| prospectiva (40) | Cobertura: Sentinel-2 utilizable | 37/40 | 29 | 92,8 % | 83,8–100,0 % |
| prospectiva (40) | Cobertura: MCD64A1 legible | 36/40 | 29 | 90,3 % | 79,7–98,2 % |
| prospectiva (40) | Cobertura: documento verificado | 6/40 | 29 | 12,5 % | 3,0–22,3 % |
| prospectiva (40) | Corroboración satelital (S2 o MCD) | 9/38 | 28 | 21,1 % | 8,8–36,5 % |
| prospectiva (40) | Corroboración solo Sentinel-2 | 8/37 | 27 | 19,4 % | 8,0–33,6 % |
| prospectiva (40) | Precisión documental, probable + suspected | 5/5 | 5 | 100,0 % | 56,5–100,0 % |

- La muestra prospectiva usa estimadores ponderados, por eso la estimación difiere de k/n.
- *Corroboración* no es precisión: dice en qué proporción se vio superficie quemada donde había imagen utilizable. Las señales ambiguas o no robustas cuentan en el denominador como no corroboradas.
- Con proporción 0 o 1 el intervalo es Wilson con n = sitios; con menos de 5 sitios no se informa.
- Cotas de precisión sobre todos los predichos: original 60,0–92,0 %; prospectiva 27,8–100 %.

## 3. No calculables

| Métrica | Qué falta |
|---|---|
| Sensibilidad y FNR | un universo independiente de incendios ocurridos |
| Especificidad y FPR | un universo de lugares y fechas sin incendio |
| F1 | depende de la sensibilidad |

`1 − precisión` es la tasa de falsos descubrimientos, **no** la FPR. Precisión no es recall.

## 4. Desglose

| Muestra | Corte | Grupo | Eventos | k/n | Sitios | Corroboración | IC 95 % | Etiquetas documentales |
|---|---|---|---|---|---|---|---|---|
| original | clase | `other_thermal_anomaly` | 1 | 0/1 | 1 | 0,0 % | 0,0–79,3 % | unverified 1 |
| original | clase | `probable_wildfire` | 19 | 16/19 | 17 | 84,2 % | 63,2–100,0 % | fire 12, non_fire 2, unverified 5 |
| original | clase | `suspected_wildfire` | 6 | 3/6 | 6 | 50,0 % | 16,7–83,3 % | conflicting 1, fire 3, unverified 2 |
| original | clase | `thermal_detection` | 5 | 3/5 | 5 | 60,0 % | 20,0–100,0 % | fire 1, non_fire 1, unverified 3 |
| original | clase | `unclassified` | 2 | 1/2 | 2 | 50,0 % | no se informa | fire 1, unverified 1 |
| original | clase | `volcanic_or_persistent_source` | 5 | 0/2 | 1 | 0,0 % | 0,0–79,3 % | non_fire 2, unverified 3 |
| original | distancia | `far_gt_5km` | 33 | 21/30 | 24 | 70,0 % | 48,6–92,3 % | conflicting 1, fire 15, non_fire 4, unverified 13 |
| original | distancia | `near_le_5km` | 5 | 2/5 | 5 | 40,0 % | 0,0–80,0 % | fire 2, non_fire 1, unverified 2 |
| original | temporada | `2023-24` | 11 | 5/9 | 8 | 55,6 % | 23,1–87,5 % | fire 5, non_fire 2, unverified 4 |
| original | temporada | `2024-25` | 14 | 10/13 | 11 | 76,9 % | 50,0–100,0 % | conflicting 1, fire 5, non_fire 1, unverified 7 |
| original | temporada | `2025-26` | 13 | 8/13 | 12 | 61,5 % | 33,3–91,7 % | fire 7, non_fire 2, unverified 4 |
| prospectiva | clase | `probable_wildfire` | 9 | 6/8 | 6 | 87,3 % | 53,3–100,0 % | fire 2, unverified 7 |
| prospectiva | clase | `suspected_wildfire` | 9 | 2/9 | 8 | 20,0 % | 0,0–50,0 % | fire 3, unverified 6 |
| prospectiva | clase | `thermal_detection` | 22 | 1/21 | 16 | 5,2 % | 0,0–17,6 % | fire 1, unverified 21 |
| prospectiva | distancia | `far_gt_5km` | 30 | 8/29 | 26 | 22,8 % | 8,8–39,7 % | fire 4, unverified 26 |
| prospectiva | distancia | `near_le_5km` | 10 | 1/9 | 3 | 10,1 % | no se informa | fire 2, unverified 8 |
| prospectiva | temporada | `2023-24` | 9 | 1/9 | 8 | 9,7 % | 0,0–31,8 % | fire 2, unverified 7 |
| prospectiva | temporada | `2024-25` | 13 | 2/13 | 12 | 15,4 % | 0,0–39,4 % | fire 1, unverified 12 |
| prospectiva | temporada | `2025-26` | 18 | 6/16 | 13 | 34,2 % | 14,1–61,3 % | fire 3, unverified 15 |

Grupos chicos: sirven para describir, no para comparar. En la muestra prospectiva la corroboración cae con la clase térmica: 6 de 8 `probable`, 2 de 9 `suspected`, 1 de 21 `thermal_detection`. Eso **no prueba que los eventos chicos sean falsos**: de los 23 con incendio documentado, Sentinel-2 no vio cicatriz concluyente en 4, todos de 26 detecciones o menos.

## 5. H1, H2 y H3

H1, H2 y H3 estaban escritas en el roadmap unas tres horas antes del commit de resultados. Lo posterior fue el corte de 6 km de H3 y la muestra elegida a mano. **Las tres quedan como exploratorias, sin "aprobado".**

| Hipótesis | Phase 1.3 | `v1.3.1`, muestra original |
|---|---|---|
| H1: `probable` con ≥ 10 detecciones | 16/16, `passed` | 16 eventos: 12 con documento de incendio, 4 sin documento, ninguno en contra. 15 de 16 con señal satelital |
| H2: clase volcánica | 5/5, `passed` | 2 de 5 con documento. Los 5 son **1 solo sitio** |
| H3: ≤ 2 detecciones | 3/3 con corte de 6 km | sin corte: 14 eventos, 3 incendio, 2 no forestal, 9 sin etiqueta |

La muestra prospectiva no tiene eventos para H1 ni H2. De los 18 `probable` con ≥ 10 detecciones, 16 ya estaban en la original y 2 quedaron en la reserva; los 5 volcánicos estaban en la original.

## 6. Prohibido concluir

- Que HUMO tiene una precisión validada para el catálogo completo.
- Que los 38 eventos representan a los 142.
- Que un evento sin cicatriz o sin documento es un falso positivo.
- Que HUMO detecta una proporción determinada de los incendios.

## 7. Límites del análisis

- El bootstrap remuestrea sitios, no respeta los estratos y no aplica corrección por población finita (40 de 104).
- Las etiquetas documentales dependen de una búsqueda no simétrica (`EXTERNAL_EVIDENCE_REMEDIATION.md` §6).
- El código anterior se conserva sin cambios en `legacy_metrics_v1_3.py`, solo para reproducir Phase 1.3.
