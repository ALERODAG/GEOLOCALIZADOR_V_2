# Sistema Web de Optimización Inteligente de Rutas

Aplicación personal para registrar direcciones, calcular el orden óptimo de visita y seguir un recorrido en tiempo real desde el navegador.

El proyecto quedó implementado con **FastAPI + SQLite + React/Vite + Leaflet**, usando **Nominatim**, **OSRM** y **Google OR-Tools**. Se eligió SQLite en lugar de MySQL para simplificar el despliegue local de un único usuario; la capa de datos usa SQLAlchemy asíncrono y migraciones de Alembic.

## Funcionalidades

- CRUD de direcciones con geocodificación automática y coordenadas manuales.
- Deduplicación de direcciones y caché persistente de geocodificación.
- Caché de matrices de distancia/tiempo entre coordenadas, con consultas OSRM por bloques para rutas grandes.
- Optimización con OR-Tools por **menor distancia** o **menor tiempo**, con regreso opcional al origen.
- Mapa interactivo con origen, destinos numerados, destinos visitados, ubicación actual y ruta restante destacada sobre el tramo ya recorrido.
- Recorridos con estados: borrador, planificado, en curso, pausado y finalizado.
- Actualización dinámica durante el recorrido:
  - seguimiento con `navigator.geolocation.watchPosition()`;
  - umbral de desviación configurable;
  - debounce, frecuencia mínima de recálculo y cancelación de solicitudes obsoletas;
  - control optimista de versión;
  - conservación de la última ruta válida si el proveedor falla.
- Agregar, quitar y marcar destinos como visitados sin reiniciar el recorrido.
- Modificar una dirección vinculada a la ruta activa y recalcular automáticamente si cambian sus coordenadas o su dirección.
- Enlace directo al próximo destino en Google Maps como opción de navegación externa.
- Interfaz adaptable a escritorio, tableta y móvil.
- Pruebas de backend sin llamadas a servicios externos y pruebas de frontend.

## Estructura

```text
SISTEMA_GEOLOCALIZACION/
├── backend/
│   ├── app/
│   │   ├── api/v1/routes/       # direcciones, ubicación, recorridos, salud
│   │   ├── core/                # configuración, logging, errores, middleware
│   │   ├── database/            # conexión async y base declarativa
│   │   ├── models/              # tablas SQLAlchemy
│   │   ├── providers/           # Nominatim, Google, OSRM y registro
│   │   ├── repositories/        # acceso a datos y cachés
│   │   ├── schemas/             # contratos Pydantic
│   │   ├── services/            # lógica de negocio
│   │   ├── utils/               # geo, texto y distancias
│   │   └── main.py
│   ├── alembic/                 # migraciones
│   ├── tests/                   # pytest con proveedores falsos
│   ├── data/                    # base SQLite local
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/          # paneles, mapa, formularios
│   │   ├── context/             # estado global y acciones
│   │   ├── hooks/               # seguimiento GPS
│   │   ├── services/            # cliente Axios
│   │   ├── utils/               # geometría y política de recálculo
│   │   └── test/
│   ├── package.json
│   └── .env.example
└── README.md
```

## Requisitos

- Python 3.11+
- Node.js 20+ y npm
- Navegador con geolocalización (Chrome, Edge, Firefox, Safari)

## Instalación del backend

Desde PowerShell:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
python -m alembic upgrade head
```

El archivo `.env` es opcional si se usan los valores por defecto. La base se crea en `backend/data/geolocalizacion.db`.

Variables principales:

| Variable | Valor por defecto | Descripción |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite+aiosqlite:///./data/geolocalizacion.db` | Conexión SQLite asíncrona |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Orígenes permitidos |
| `GEOCODING_PROVIDER` | `nominatim` | Proveedor de geocodificación |
| `ROUTING_PROVIDER` | `osrm` | Proveedor de rutas |
| `NOMINATIM_USER_AGENT` | `sistema-rutas-personal/0.1` | Identificación ante Nominatim |
| `OSRM_URL` | `https://router.project-osrm.org` | Servidor OSRM |
| `GOOGLE_MAPS_API_KEY` | vacío | Opcional para geocodificación Google |
| `GEOCODING_PROXIMITY` | `-74.10,4.62` | Centro de búsqueda (Bogotá–Soacha) |
| `GEOCODING_BBOX` | `-74.35,4.45,-73.95,4.85` | Área permitida para geocodificar |
| `DESVIACION_UMBRAL_METROS` | `120` | Umbral de desviación |
| `RECALC_MIN_INTERVAL_SECONDS` | `25` | Frecuencia mínima de recálculo |
| `OPTIMIZATION_TIME_LIMIT_SECONDS` | `3` | Límite de OR-Tools |
| `OPTIMIZATION_MAX_DESTINOS` | `200` | Máximo de destinos por recorrido |

Ejecutar la API:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

- API: `http://127.0.0.1:8000/api/v1`
- Swagger: `http://127.0.0.1:8000/docs`
- Salud: `http://127.0.0.1:8000/health`

Se recomienda un solo worker de Uvicorn por el uso de SQLite en modo WAL.

## Instalación del frontend

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Abrir `http://localhost:5173`. El proxy de Vite envía `/api` hacia `http://127.0.0.1:8000`.

Para una compilación de producción:

```powershell
npm run build
npm run preview
```

## Pruebas

Backend:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

Cobertura funcional actual: direcciones, caché geográfica, matrices y caché de tramos, optimización por distancia/tiempo, regreso al origen, fallback heurístico, recorridos, agregar/eliminar/visitar destinos, recálculo, conflictos de versión, ubicación y fallos de proveedores. Los tests usan proveedores falsos y nunca consultan servicios externos.

Frontend:

```powershell
cd frontend
npm test
```

Incluye pruebas de geometría y recorte de ruta restante, política de desviación/debounce, cliente API, estados y una prueba de integración de los paneles con Axios simulado.

Verificación ejecutada:

```text
Backend: 81 passed
Frontend: 65 passed
Frontend build: correcto
Alembic check: sin operaciones pendientes
Smoke test real: salud + direcciones + optimización OSRM + marcar visitado
```

## API principal

| Método | Ruta | Uso |
| --- | --- | --- |
| `GET` | `/api/v1/direcciones` | Listar/buscar direcciones |
| `GET` | `/api/v1/direcciones/{id}` | Obtener dirección |
| `GET` | `/api/v1/direcciones/buscar?q=` | Búsqueda |
| `POST` | `/api/v1/direcciones` | Crear y geocodificar |
| `PUT` | `/api/v1/direcciones/{id}` | Actualizar |
| `DELETE` | `/api/v1/direcciones/{id}` | Eliminación lógica |
| `POST` | `/api/v1/ubicacion/actualizar` | Guardar ubicación actual |
| `GET` | `/api/v1/ubicacion/actual` | Consultar última ubicación |
| `POST` | `/api/v1/recorridos` | Crear recorrido |
| `GET` | `/api/v1/recorridos` | Listar recorridos |
| `GET` | `/api/v1/recorridos/{id}` | Obtener recorrido |
| `PUT` | `/api/v1/recorridos/{id}` | Cambiar nombre/estado/configuración |
| `DELETE` | `/api/v1/recorridos/{id}` | Eliminar recorrido |
| `POST` | `/api/v1/recorridos/{id}/optimizar` | Optimizar |
| `POST` | `/api/v1/recorridos/{id}/agregar-destino` | Agregar destino |
| `DELETE` | `/api/v1/recorridos/{id}/destinos/{direccion_id}` | Quitar destino |
| `POST` | `/api/v1/recorridos/{id}/marcar-visitado` | Marcar visitado |
| `POST` | `/api/v1/recorridos/{id}/recalcular` | Recalcular desde ubicación actual |
| `GET` | `/api/v1/recorridos/{id}/ruta` | Consultar ruta actual |
| `GET` | `/api/v1/recorridos/{id}/calculos` | Historial de cálculos |
| `GET` | `/api/v1/recorridos/{id}/calculos/{calculo_id}` | Detalle de un cálculo |
| `POST` | `/api/v1/recorridos/{id}/correcciones` | Proponer corrección histórica |
| `GET` | `/api/v1/correcciones` | Listar correcciones |
| `GET` | `/api/v1/correcciones/{id}` | Corrección con su bitácora |
| `POST` | `/api/v1/correcciones/{id}/aprobar` | Aprobar |
| `POST` | `/api/v1/correcciones/{id}/rechazar` | Rechazar |
| `POST` | `/api/v1/correcciones/{id}/aplicar` | Aplicar |
| `POST` | `/api/v1/correcciones/{id}/revertir` | Revertir |

Los errores usan el formato:

```json
{
  "error": {
    "codigo": "VERSION_DESACTUALIZADA",
    "mensaje": "La versión está desactualizada.",
    "detalles": null,
    "request_id": "..."
  }
}
```

## Flujo de optimización

1. Se resuelve el origen: ubicación enviada, última ubicación del recorrido o punto de partida guardado.
2. Se obtienen los destinos pendientes con coordenadas.
3. Se solicita la matriz de distancias/tiempos a OSRM; los tramos se guardan en caché.
4. OR-Tools resuelve el orden; si falla, se usa una heurística vecino más cercano + 2-opt.
5. Se solicita la geometría por carretera y se persisten métricas, tramos y advertencias.
6. Se incrementa la versión del recorrido.

La caché geográfica evita repetir consultas a Nominatim. La caché de rutas evita repetir matrices OSRM. Los proveedores están detrás de interfaces para poder sustituirlos sin cambiar la lógica de negocio.

## Actualización dinámica

Mientras el recorrido está `en_curso`, el frontend observa la posición GPS:

- actualiza la ubicación persistida con un intervalo mínimo;
- calcula la distancia a la polilínea de la ruta;
- si supera `120 m`, programa un recálculo con **debounce de 4 s**;
- no recalcula antes de **25 s** desde el último recálculo;
- cancela solicitudes anteriores con `AbortController`;
- envía `version_esperada` para evitar sobrescribir cambios concurrentes;
- si el proveedor falla, mantiene la última ruta y muestra una advertencia.

Agregar destinos, quitarlos o marcarlos como visitados también recalcula la ruta de inmediato.

## Corrección histórica

Cada optimización guarda un snapshot inmutable en `recorrido_calculos`: regla aplicada, configuración, coordenadas de origen y destinos, matriz de distancias/tiempos comprimida, orden resultante, métricas y hashes de insumos y resultado. El histórico sobrevive a la eliminación del recorrido.

Si se descubre que una regla estaba mal configurada, no se sobrescribe nada. Se **propone** una corrección (`POST /recorridos/{id}/correcciones`), que recalcula en seco desde el snapshot y devuelve el diff (orden y métricas antes/después) sin tocar el recorrido operativo. Luego se **aprueba**, se **aplica** y, si hace falta, se **revierte**; cada transición queda en `correccion_eventos` con hash encadenado.

Reglas de diseño:

- Solo se corrigen resultados calculados; `estado_visita` y `fecha_visita` nunca se alteran.
- El cálculo original permanece; "superado" se deriva de la corrección aplicada.
- Las tablas `recorrido_calculos` y `correccion_eventos` son inmutables por disparadores SQLite.
- `HISTORICO_HABILITADO=false` desactiva el registro sin afectar la operación normal.

## Notas operativas

- Aplicación local sin autenticación: mantenerla escuchando en `127.0.0.1`.
- Nominatim y OSRM públicos tienen límites de uso. Para uso intensivo, configurar instancias propias mediante `NOMINATIM_URL`, `OSRM_URL` y `GEOCODING_PROVIDER`.
- La geolocalización del navegador requiere permiso del usuario. En `localhost` funciona sin HTTPS; para acceder desde otro dispositivo de la red se necesita HTTPS o un navegador que lo permita.
- No se almacena un historial continuo de GPS: solo la última ubicación necesaria para el recorrido.
