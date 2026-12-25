# Vigilancia diaria de focos con GitHub Actions

Reemplazo del escenario de Make `humo_firms_nrt_diario` (6939387). Preparado el 25/12/2026.
**Todavía no está publicado ni corrió en GitHub.** Make sigue encendido hasta comprobar que esto funciona.

- Código: `src/vigilancia_focos.py` (solo biblioteca estándar de Python).
- Tarea programada: `.github/workflows/vigilancia_focos.yml`, todos los días a las 09:17 de Argentina.

## Qué hace

1. Pide los últimos 5 días (UTC) de NOAA-20 y NOAA-21. Si una corrida se pierde, la siguiente recupera esos focos.
2. Descarta la confianza `l` y los focos que ya estaban guardados.
3. Si hay focos nuevos a 40 km o menos de una de las 10 localidades, abre un issue con la tabla.
4. Guarda dos CSV en la rama `vigilancia-datos`: `focos.csv` y `estado_fuente.csv`.
5. Si una fuente no entregó datos, la corrida termina en rojo.

El issue se abre antes de guardar. Si falla, los focos no quedan como vistos y la próxima corrida vuelve a avisar.

| `estado` | Significado |
|---|---|
| `CON_DETECCIONES` | FIRMS devolvió filas (antes del filtro de confianza) |
| `SIN_FOCOS` | La fuente cubre hasta ayer y no hubo detecciones |
| `FUENTE_SIN_DATOS` | La fuente no llega hasta ayer. **No es ausencia de fuego** |
| `SIN_VERIFICAR` | No hubo filas y no se pudo leer la disponibilidad |
| `ERROR_DESCARGA` | FIRMS no contestó, o rechazó la clave |

## Diferencias con el escenario de Make

- **Zona más grande.** El bbox de Make (`-72.3,-43.4,-70.8,-40.8`) deja afuera parte del círculo de 40 km de Villa La
  Angostura, Trevelin y Dina Huapi. Acá es `-72.3,-43.6,-70.5,-40.3`, y un test comprueba que cubra las 10 localidades.
- La distancia es haversine, no la aproximación equirrectangular.
- El mismo fuego puede aparecer dos veces, una por satélite. No sumar filas de NOAA-20 y NOAA-21 como focos distintos.

## Puesta en marcha

GitHub solo corre tareas programadas desde la rama principal, y el `main` publicado no tiene el resto del trabajo
local. Estos archivos no dependen de nada más: se pueden subir solos, en una rama que salga de `origin/main`.

1. Cargar la clave: *Settings → Secrets and variables → Actions → New repository secret*, con nombre `FIRMS_KEY`.
   No pegarla en ningún archivo, issue ni comentario: el repo es público.
2. Llevar los archivos a `main` con un PR.
3. *Actions → Vigilancia de focos → Run workflow*, con **prueba** marcado. No guarda datos ni abre issues.
   Con `hasta` = `2026-11-26` tiene que mostrar 2 focos cerca de Bariloche.
4. Repetir sin **prueba** y con `hasta` vacío. Tiene que aparecer la rama `vigilancia-datos` con los dos CSV.
5. En *Watch*, activar los avisos de issues para recibir las alertas por mail.
6. Después de unos días de corridas correctas, apagar el escenario de Make.

## Límites

- GitHub puede atrasar o descartar una corrida programada. Los 5 días de ventana cubren hasta 3 corridas seguidas perdidas.
- En un repo público, GitHub desactiva las tareas programadas tras 60 días sin actividad. No se sabe si los commits de
  la propia tarea cuentan como actividad. Se reactiva desde la pestaña *Actions*.
- Los issues y los CSV son **públicos**, como el resto del repo.
- Un foco es una detección satelital, no un incendio confirmado. Las nubes o el horario de paso pueden ocultar un fuego.
- Corre una vez por día: no sirve como alerta temprana de emergencia.
