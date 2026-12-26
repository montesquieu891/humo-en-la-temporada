# Guía de Operaciones y Despliegue (`OPERATIONS.md`)

## 1. Requisitos e Instalación Local
- Python 3.11+ (probado en Python 3.13.7) y Docker Desktop (para PostGIS `16-3.4`).
- Instalar el paquete en modo editable:
```powershell
python -m pip install -e ".[dev]"
```

## 2. Variables de Entorno
Copiar [`.env.platform.example`](file:///c:/Users/Usuario/OneDrive/Escritorio/poyectos%20sin%20terminar/humo/.env.platform.example) o definir en entorno:
- `HUMO_DATABASE_URL`: cadena SQLAlchemy (ej. `postgresql+psycopg://humo:humo_dev_password@localhost:5433/humo`). Si se omite, usa `sqlite:///data/platform/humo_platform.db`.
- `FIRMS_KEY`: clave gratuita de NASA FIRMS (nunca se imprime en logs; se redacta automáticamente).
- `HUMO_BBOX`: por defecto `-72.3,-43.4,-70.5,-39.4` (Patagonia andina).

## 3. Despliegue con Docker Compose
> Nota: El puerto expuesto de PostGIS en el host es `5433` por defecto (`${HUMO_PG_PORT:-5433}:5432`) para evitar colisiones con instancias PostgreSQL locales en `5432`.

```powershell
docker compose up -d postgis
docker compose build humo-engine
docker compose run --rm humo-engine status
```

## 4. Comandos CLI (`humo-engine` / `python -X utf8 -m humo_platform.cli`)
- **Reconstrucción histórica (read-only sobre `data/raw/firms_crudo_sp*.csv`):**
```powershell
python -X utf8 -m humo_platform.cli reconstruct-history --export-version 1.3.2
```
- **Ingesta incremental multisensor desde NASA FIRMS API:**
```powershell
python -X utf8 -m humo_platform.cli ingest --start 2025-02-16 --end 2025-03-01 --bbox=-72.0,-43.3,-71.0,-42.6 --sources VIIRS_SNPP_SP VIIRS_NOAA20_SP VIIRS_NOAA21_SP MODIS_SP
```
- **Comparación contra clustering DBSCAN anterior:**
```powershell
python -X utf8 -m humo_platform.cli compare-legacy
```
- **Ficha auditable de un evento:**
```powershell
python -X utf8 -m humo_platform.cli explain-event --event-id EVT-20250220-4292S-7162W-5d721222
```
- **Estado del registro persistente:**
```powershell
python -X utf8 -m humo_platform.cli status
```

## 5. Ejecución de Pruebas Automatizadas (`pytest`)
```powershell
$env:HUMO_TEST_POSTGIS_URL='postgresql+psycopg://humo:humo_dev_password@localhost:5433/humo_v1_1_1'
python -X utf8 -m pytest -v
```

## 6. Respaldo de los datos que Git no guarda
Un respaldo nunca se pisa: usar una carpeta nueva cada vez, en otro disco. Repetirlo después de cada descarga.
```powershell
python -X utf8 src/respaldo_datos.py crear --destino E:/respaldos/AAAA-MM-DD
python -X utf8 src/respaldo_datos.py verificar --destino E:/respaldos/AAAA-MM-DD
python -X utf8 src/respaldo_datos.py restaurar --destino E:/respaldos/AAAA-MM-DD --solo "data/raw/firms_crudo_sp*"
```
- **Primer respaldo:** 25/12/2026, 266 archivos y 433,7 MB. SHA-256 de su `MANIFIESTO.json`: `6b8a5ae2a4047e3a9ed860c5b5d7736cc58f813a7a46c2e5633b7706a466417b`. El manifiesto lista archivos locales y no se publica.
- **No incluye** `.env` (secretos) ni la base PostGIS de Docker.
- **Falta una copia fuera de esta computadora.**
