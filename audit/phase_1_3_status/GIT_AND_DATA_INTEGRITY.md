# Integridad de Git y de los datos

## 1. Versiones y ramas

| Elemento | Estado |
|---|---|
| `v1.1.0` | Tag anotado → `ad6325d`. Intacto |
| `v1.1.1` | Tag anotado → `55ce5b9`, igual que `main`. Intacto |
| Phase 1.3 original | `0928894`, rama `phase-1-3/external-validation`. Sin cambios en sus datos ni informes |
| Remediación | `380a196`, rama `phase-1-3-1/scientific-remediation` |
| Primera auditoría | Archivada en `6919b4a` |
| Tags v1.3.0 y v1.3.1 | **No existen** |
| Fusión a `main` | No se hizo |

## 2. Publicación

El repositorio de GitHub es **público**. Al consultarlo:

| Referencia | Publicada |
|---|---|
| `main` | Solo hasta `d216d8f`; 6 commits locales sin subir |
| Rama de remediación | Hasta `6919b4a` |
| `3d5fdf1` | No |
| Tags `v1.1.0` y `v1.1.1` | No |

La rama se subió mientras se hacía esta evaluación; no lo hizo esta evaluación. Con ella quedaron públicos los documentos que todavía declaran 92,11 % y H1/H2 = 100 %. No se encontraron en Git las cuatro credenciales del `.env` comprobadas.

## 3. Cambios durante la evaluación

El commit `3d5fdf1` (11:35, Phase 4) apareció con la evaluación en curso:

- Agrega nueve documentos en `docs/research/phase_4_territorial/`. No toca código, bases ni datos.
- Su texto dice que el usuario aprobó ese prerregistro y que, antes de cerrar la auditoría de Phase 1.3, solo se harán las etapas 4.0 y 4.1.
- **Está en la rama de la remediación.** Mezcla dos fases: conviene indicarle al auditor el commit exacto (`6919b4a`) y no la punta de la rama.

También avanzó la rama `claude/loving-wilbur-d959a9`, de otro *worktree* (de `5907d6d` a `4f44513`). No se revisó: es ajena a esta evaluación.

## 4. Cambios sin commit

| Archivos | Origen |
|---|---|
| 9 modificados en `docs/roadmap/` | Esta misma sesión, a pedido del usuario (taxonomía de siete niveles) |
| `docs/research/intelligence_architecture/` | Ídem |
| `audit/phase_1_3_status/` | Esta evaluación |

No se encontraron modificaciones accidentales.

## 5. Integridad de los datos

| Comprobación | Resultado |
|---|---|
| Archivos congelados antes de la remediación | 193 de 202 iguales. Los otros 9 son los de `docs/roadmap/` de la tabla anterior; su versión en Git coincide |
| Siete versiones derivadas | Hash igual al del manifiesto |
| Protocolo bloqueado | Hash correcto. **No prueba que fuera anterior a los resultados:** entró en el mismo commit |
| Base `humo_v1_3_1` | 164 eventos: 142 canónicos y 22 fusionados. 23 confirmados, 13 con área respaldada, 5 refutados, 1 en conflicto, 100 sin verificar |
| Base `humo_v1_3_0` | Conservada: 25 confirmados, 10 refutados, 107 sin verificar |
| Historial de evidencia | 220 registros y 220 entradas |

**Riesgo:** los datos crudos, los `.parquet` y las bases no están en Git. No se encontró documentado un respaldo.

## 6. Qué hizo esta evaluación

- Solo creó `audit/phase_1_3_status/`.
- Consultó las bases del proyecto en solo lectura.
- Corrió tests y reconstrucciones en una copia aislada y en un contenedor propio, ya eliminado.
- No creó commits, tags ni ramas.
