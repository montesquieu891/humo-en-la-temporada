# Evaluación de gates

Los gates se evalúan por separado. Que pasen los tests no aporta nada al gate científico.

| Gate | Estado |
|---|---|
| Engineering | **CONDITIONAL** |
| Scientific | **FAIL** |
| Data Integrity | **CONDITIONAL** |
| Product | **NOT EVALUATED** |
| Independent Audit | **FAIL** |

## Engineering — CONDITIONAL

**A favor**
- Los 113 tests pasan: 104 sin base de datos y 9 con PostGIS descartable, más una copia de la base `humo`.
- Migraciones 001 a 004 aplicadas desde cero; catálogo reconstruido idéntico (164 eventos).
- Los tests detectan sabotajes: al romper la regla de conflicto fallan 7; al ocultar un 403, 3; al no exigir hash, 1.
- No se encontraron en Git las cuatro credenciales largas del `.env`.

**Condiciones**
- El comando de reconstrucción documentado termina con `FileExistsError`.
- No hay versiones de dependencias fijadas.
- Un test depende de una base no documentada.

## Scientific — FAIL

- El dictamen vigente es `FAIL` y nadie independiente lo revirtió.
- No hay precisión ni sensibilidad estimadas para el catálogo.

**Criterios de la especificación de Phase 1.3**

| Criterio | Resultado | Cumple |
|---|---|---|
| §18: al menos 30 eventos etiquetados con procedencia verificable | 29 con documento (23 a favor, 5 en contra, 1 en conflicto); 14 de ellos con fuente primaria | **No.** Sería sí (42) solo si se aceptan etiquetas satelitales, que el propio motor no admite como confirmación |
| §18: métricas honestas por estrato | Publicadas, con los casos no calculables | Sí |
| §20: verificar al menos el 50 % de la muestra; si no, limitar lo que se afirma | Muestra original: 78,9 % (30/38), elegida a mano. Muestra aleatoria: **24,6 % ponderado** (11/40), IC 95 % 11,7 a 39,1 % | **No** en la muestra representativa |

La especificación habla de "la muestra estratificada" sin prever dos muestras. Decidir cuál cuenta es del responsable del proyecto. Con la aleatoria, §20 obliga a restringir las afirmaciones públicas a "anomalías térmicas persistentes".

**Lo que mejoró:** la radiometría, las lecturas de MCD64A1 y la aritmética son correctas y se reproducen. Eso muestra que los cálculos están bien, no que HUMO identifique incendios con una precisión conocida.

## Data Integrity — CONDITIONAL

**A favor**
- Los archivos de las siete versiones derivadas coinciden con sus manifiestos.
- Los originales de Phase 1.3 no cambiaron.
- Los estados de los 78 eventos se recalculan desde los registros.
- Las restricciones de la migración 004 están activas.

**Condiciones**
- Una cifra mal citada (ST-06).
- 23 fuentes de prensa sin copia.
- Datos crudos y derivados sin respaldo en Git ni ubicación documentada.

## Product — NOT EVALUATED

La especificación de la fase lo marca como no aplicable. No hay interfaz ni pruebas con usuarios que evaluar. Mientras el gate científico no pase, la política del proyecto prohíbe exponer estos resultados como verdad científica.

## Independent Audit — FAIL

- Existe una sola auditoría independiente: [`FAIL`](../phase_1_3_independent/FINAL_VERDICT.md).
- La remediación pide una segunda y reservó 64 eventos sin analizar para ella.
- Esta evaluación no la reemplaza.
