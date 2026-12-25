# Evaluación de reproducibilidad

## Conclusión

**Los cálculos se reproducen en esta máquina. Una tercera persona no puede repetir todo solo con el repositorio.** Reproducir un cálculo no valida la conclusión: solo muestra que los mismos datos dan el mismo número.

## 1. Reproducción de cálculos

| Paso | Resultado | Cómo |
|---|---|---|
| Sentinel-2 y MCD64A1 | **78/78 idénticos** (estado, hectáreas y MCD64A1) | Re-ejecución en vivo en una copia aislada |
| MCD64A1 | 71/71 | Lector escrito para esta evaluación |
| Radiometría | 21 eventos | Producto original de ESA, con código propio |
| Sorteo de la muestra | Idéntico | Repetido con la misma semilla |
| Métricas | Idénticas | Recalculadas; corroboración y precisión también con código propio |
| Estados de evidencia | 78/78 | Recalculados desde los registros |
| Catálogo | 164/164 eventos | Base vacía, migraciones y reconstrucción |
| Exportación v1.3.1 | Mismo contenido (`content_sha256` en las 4 tablas) | Los bytes difieren en dos archivos |
| Tests | 113 pasan | Sin base: 104. Con PostGIS: los 9 restantes |

## 2. Lo que una tercera persona no puede hacer

| Obstáculo | Consecuencia |
|---|---|
| Los CSV crudos de FIRMS y los `.parquet` no están en Git | No puede reconstruir el catálogo sin una clave propia, y NASA puede reprocesar los datos |
| El comando documentado falla (`derived/v1.3.1 already exists`) | Tiene que descubrir `--no-export`, `--export-version` u `--overwrite-export` |
| Sin versiones fijadas | Otra instalación puede dar otro resultado |
| Lector raster solo en un extra opcional | La instalación básica no alcanza para el paso satelital |
| 23 notas de prensa sin copia | No puede repetir la verificación documental |
| Test que necesita la base `humo` con v1.0.0 | Falla en un entorno limpio |

Entorno usado: Python 3.13.7, numpy 2.3.4, pandas 2.3.3, geopandas 1.2.1, rasterio 1.5.2, shapely 2.2.0, pyproj 3.8.0, pyarrow 23.0.0, SQLAlchemy 2.0.35.

## 3. Reproducción y validación

| Resultado | ¿Se reproduce? | ¿Está validado? |
|---|---|---|
| Reflectancia y dNBR | Sí | Sí, contra el producto ESA |
| Superficie MCD64A1 leída | Sí | La lectura sí. Que coincida con el terreno, no |
| Cicatriz atribuida a un evento | Sí | Parcialmente: 6 de 31 pasan todos los controles |
| Hectáreas quemadas | Sí | No: sin perímetros de campo |
| Incendio confirmado | Sí | Para 23 eventos, con distinta fuerza documental |
| Precisión del catálogo | La cuenta, sí | No |

## 4. Límites de esta comprobación

- Se usó la misma máquina y los mismos datos crudos que la remediación.
- La re-ejecución satelital usa el código del proyecto. La comprobación con código propio cubre 21 eventos en Sentinel-2 y 71 en MCD64A1.
- No se analizaron los 64 eventos reservados, para no contaminarlos.
