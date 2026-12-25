# Trabajo restante

Nada de esto se ejecutó: esta tarea era solo diagnóstica.

## 1. Para hacer la segunda auditoría

No hay ningún impedimento técnico para empezar. Hace falta:

1. **Un auditor que no haya participado** en la remediación ni en esta evaluación.
2. **Un commit fijo:** `6919b4a`.
3. **Los datos que no están en Git:** CSV crudos, `.parquet` y acceso de lectura a las bases.
4. **Una decisión del responsable** sobre qué muestra cuenta para los criterios §18 y §20.

### Qué debería atacar

| Prioridad | Tema | Motivo |
|---|---|---|
| 1 | Las 10 confirmaciones que dependen solo de prensa, y las 6 a más de 3 km | Tolerancia fijada después de ver los datos |
| 2 | Los 64 eventos reservados | Única parte que nadie miró |
| 3 | Las 25 cicatrices que no pasan todos los controles | 16 sin placebo válido y 12 sensibles; 3 en ambos grupos |
| 4 | Criterios §18 y §20 | La remediación no los evaluó |
| 5 | La causa de IA-001 | Contradice a la primera auditoría; aquí se confirmó, pero sin independencia plena |
| 6 | `f1101203` | 12 % de diferencia con ESA |

## 2. Correcciones convenientes antes de auditar

Son chicas y evitan que el auditor pierda tiempo. Si se hacen, cambia el commit a auditar.

| Tarea | Hallazgo |
|---|---|
| Corregir el comando de reconstrucción documentado | ST-05 |
| Corregir la cifra de Arroyo Cretón o citar el parte que dice 635 | ST-06 |
| Fijar versiones de dependencias | — |
| Documentar la base que necesita el test | ST-07 |
| Actualizar `PROJECT_STATE.md`, RM-011, ADR-019 y las filas 1.2 y 1.3 del Master Roadmap | ST-02 |
| Declarar el umbral conjunto de 0,45 | ST-08 |

**La más urgente es la de los documentos generales:** es pública y contradice el dictamen vigente.

## 3. Problemas que siguen abiertos

| Tema | Qué lo resuelve |
|---|---|
| Pocas etiquetas en la muestra aleatoria (IA-005) | Registros oficiales completos por fecha y lugar, no más imágenes |
| Vertedero de Bariloche (IA-009) | Capa territorial de Phase 4 y fechas municipales |
| Prensa sin copia (ST-04) | Definir cómo conservar prueba sin infringir derechos de autor |
| Reemplazo de evidencia (ST-03) | Exigir autor, fecha y revisión de otra persona |
| URL genéricas e independencia autodeclarada (IA-004) | Un control que no dependa de quien carga |
| Evidencia de eventos fusionados (N-04) | Definir la regla antes de que ocurra un caso |
| Hectáreas (N-06) | Perímetros oficiales o de campo |

## 4. Qué falta para cada estado

| Estado | Falta |
|---|---|
| `READY_FOR_INDEPENDENT_AUDIT` | **Alcanzado** |
| `SCIENTIFICALLY_APPROVED` | Segunda auditoría satisfactoria, y resolver §18 y §20: más etiquetas documentales, o limitar formalmente lo que HUMO afirma |

La segunda auditoría puede volver a dar `FAIL` aunque el código esté bien, porque la evidencia para medir precisión es insuficiente.

## 5. Efecto sobre otras fases

Phases 2, 3 y 4 dependen de la aprobación de Phase 1.3. RM-011 dice que ya están habilitadas; con el dictamen actual, no lo están. La implementación de Phase 4 tampoco debería empezar.
