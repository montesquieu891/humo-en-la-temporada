# Dictamen de la remediación (`v1.3.1`)

## `REMEDIATION_COMPLETE_PENDING_INDEPENDENT_AUDIT`

**No es una aprobación científica.** El dictamen vigente de Phase 1.3 sigue siendo `FAIL` hasta que una segunda auditoría independiente lo revise. Quien remedió no puede auditarse.

## 1. Criterios de aceptación

| Criterio | Cumple | Evidencia |
|---|---|---|
| dNBR físicamente válido y reproducible | sí | 0 % de \|dNBR\| > 2 en 78 eventos |
| Sin radiometría inválida sin tratar | sí | píxeles inválidos contados por causa, sin clipping |
| Áreas recalculadas en todos los eventos | sí | 38 originales y 40 nuevos; 8 sin imagen utilizable quedan sin área |
| Evidencia institucional trazable | sí | 45 afirmaciones con URL, hash y correspondencia |
| Ninguna confirmación solo por referencia genérica | sí | política, restricciones de base y tests |
| MCD64A1 funcionando | sí | 71 de 78 leídos; en 7 el catálogo no tiene producto |
| Denominadores transparentes | sí | k/n, sitios y no calculables |
| Sin hipótesis posteriores como confirmatorias | sí | H1–H3 exploratorias |
| Dependencia espacial explícita | sí | intervalos por sitio |
| Contradicciones preservadas | sí | `conflicting` e historial |
| Tests en verde | sí | 113 pasan, 0 omitidos |
| Reproducción histórica documentada | sí | catálogo idéntico a `v1.1.1` |
| Originales preservados | sí | 202 hashes iguales |

## 2. Qué se puede afirmar

- 23 eventos del catálogo tienen un documento específico que respalda un incendio en ese lugar y fecha.
- 31 de los 78 eventos analizados tienen cicatriz Sentinel-2 que supera los controles; 16 tienen superficie quemada MCD64A1.
- La muestra de Phase 1.3 sobrerrepresentaba los eventos grandes y fáciles de corroborar (65,7 % frente a 21,1 %).

## 3. Qué no se puede afirmar

- Una precisión validada de HUMO, ni qué proporción de los incendios detecta.
- Que los 100 eventos `unverified` sean falsos, ni que sean incendios.
- Que las hectáreas sean exactas.

## 4. Qué debería atacar la segunda auditoría

1. **La causa de IA-001.** Este trabajo contradice a la primera auditoría: conviene repetir la comparación con el producto ESA.
2. **Los documentos.** Abrir una muestra de URL y comprobar afirmación, fecha y lugar, sobre todo las 10 confirmaciones que dependen solo de fuentes secundarias.
3. **Las tolerancias de 3 y 5 km**, fijadas después de ver los datos.
4. **Los 64 eventos reservados**, que nadie analizó.
5. **Los 16 casos sin placebo válido** y los 20 sensibles a máscara o fecha.
6. **El hallazgo abierto N-04** (evidencia de eventos fusionados).

No se inició ninguna otra fase, no se modificó el Master Roadmap y no se hizo ningún commit.
