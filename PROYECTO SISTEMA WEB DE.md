# PROYECTO: SISTEMA WEB DE OPTIMIZACIÓN INTELIGENTE DE RUTAS

## 1. ROL Y RESPONSABILIDAD

Actúa como un arquitecto de software y desarrollador Full Stack Senior especializado en:

- Python y FastAPI.
- React y JavaScript.
- sqlite.
- Sistemas de información geográfica (GIS).
- Geolocalización GPS.
- Algoritmos de optimización de rutas.
- Arquitectura de software.
- Rendimiento y optimización de aplicaciones web.

Tu responsabilidad es diseñar y desarrollar una aplicación web funcional, escalable, modular y mantenible.

No generes todo el código desordenadamente en un único archivo. Respeta las responsabilidades de cada módulo y aplica principios SOLID, separación de responsabilidades y buenas prácticas de desarrollo.

Antes de implementar, inspecciona el proyecto existente. No sobrescribas archivos sin analizar su contenido.

---

# 2. OBJETIVO DEL PROYECTO

Desarrollar una aplicación web que permita al usuario:

1. Obtener su ubicación geográfica actual.
2. Registrar una o múltiples direcciones.
3. Almacenar las direcciones en una base de datos local.
4. Consultar direcciones previamente registradas.
5. Seleccionar las direcciones que desea visitar.
6. Calcular automáticamente el orden óptimo de visita.
7. Visualizar el recorrido en un mapa interactivo.
8. Actualizar dinámicamente la ruta mientras realiza el recorrido.
9. Agregar, modificar o eliminar destinos durante el desplazamiento.
10. Recalcular la ruta sin necesidad de reiniciar el recorrido.

La aplicación debe priorizar la rapidez de respuesta y reducir las consultas innecesarias a los servicios externos.

---

# 3. TECNOLOGÍAS

## Backend
- Python 3.
- FastAPI.
- SQLAlchemy 2.
- Pydantic.
- Alembic para migraciones.
- MySQL como base de datos local.
- Pytest para pruebas.

## Frontend
- React.
- Vite.
- JavaScript.
- Leaflet para mapas.
- React-Leaflet.
- Axios para comunicación con la API.

## Servicios geográficos
- Nominatim para geocodificación.
- OSRM para cálculo de rutas por carretera.
- Google Maps como opción externa para navegación.

## Optimización
- Google OR-Tools para optimización del orden de visita.
- Matriz de distancias y tiempos de desplazamiento.
- Algoritmos de optimización adecuados para cantidades variables de destinos.

Utiliza servicios gratuitos o de código abierto cuando sea posible.

No dependas exclusivamente de servicios públicos gratuitos para producción. Diseña una arquitectura que permita cambiar de proveedor sin modificar la lógica de negocio.

---

# 4. BASE DE DATOS LOCAL

La aplicación debe almacenar persistentemente la información en MySQL.

Diseña una base de datos normalizada que contemple, como mínimo, las siguientes entidades:

## Tabla: direcciones

Campos sugeridos:

- id.
- nombre.
- direccion_original.
- direccion_normalizada.
- ciudad.
- departamento.
- pais.
- latitud.
- longitud.
- identificador_geografico.
- observaciones.
- fecha_creacion.
- fecha_actualizacion.
- activo.

## Tabla: recorridos

Campos sugeridos:

- id.
- nombre.
- latitud_origen.
- longitud_origen.
- estado.
- distancia_total.
- tiempo_estimado.
- fecha_creacion.
- fecha_actualizacion.

## Tabla: recorrido_direcciones

Relaciona los recorridos con las direcciones seleccionadas.

Campos:

- id.
- recorrido_id.
- direccion_id.
- orden_visita.
- estado_visita.
- fecha_visita.

## Tabla: cache_geografico

Almacena resultados de geocodificación para evitar consultar repetidamente servicios externos.

Campos:

- id.
- direccion_consultada.
- direccion_normalizada.
- latitud.
- longitud.
- proveedor.
- fecha_consulta.

## Tabla: cache_rutas

Almacena información reutilizable de desplazamientos entre coordenadas.

Campos:

- id.
- origen_latitud.
- origen_longitud.
- destino_latitud.
- destino_longitud.
- distancia_metros.
- duracion_segundos.
- proveedor.
- fecha_actualizacion.

Implementa índices adecuados para las consultas frecuentes.

Establece relaciones, claves foráneas, restricciones y tipos de datos apropiados.

Utiliza transacciones para las operaciones que modifiquen varios registros.

---

# 5. ADMINISTRACIÓN DE DIRECCIONES

Implementa operaciones CRUD completas:

- Crear dirección.
- Consultar direcciones.
- Consultar dirección por ID.
- Actualizar dirección.
- Eliminar dirección.
- Buscar direcciones por nombre o dirección.
- Seleccionar múltiples direcciones para un recorrido.

Cuando se registre una dirección:

1. Validar los datos.
2. Comprobar si existe una dirección equivalente.
3. Consultar primero la caché geográfica.
4. Si no existe, consultar el servicio de geocodificación.
5. Obtener latitud y longitud.
6. Guardar los datos en MySQL.
7. Devolver la información al frontend.

No vuelvas a geocodificar direcciones que ya tengan coordenadas válidas, salvo que el usuario las modifique o solicite expresamente una actualización.

---

# 6. SISTEMA DE OPTIMIZACIÓN DE RUTAS

Esta es la funcionalidad principal del proyecto.

El sistema debe calcular el mejor orden para visitar todas las direcciones seleccionadas.

Debe considerar:

- Ubicación actual del usuario.
- Coordenadas de los destinos.
- Distancias reales por carretera.
- Tiempos estimados de desplazamiento.
- Sentidos de circulación y red vial cuando el proveedor los contemple.

No utilices exclusivamente distancias en línea recta.

Implementa Google OR-Tools para resolver el problema de optimización de rutas.

La optimización debe admitir dos modalidades:

1. Menor distancia total.
2. Menor tiempo total.

Permite configurar si el recorrido:

- Termina en el último destino.
- Regresa al punto de partida.

El algoritmo debe soportar cantidades variables de destinos.

Para conjuntos grandes de direcciones, utiliza estrategias de optimización adecuadas que eviten tiempos de procesamiento excesivos.

---

# 7. ACTUALIZACIÓN DINÁMICA DURANTE EL RECORRIDO

Esta funcionalidad tiene máxima prioridad.

La aplicación debe permitir que el usuario continúe utilizando el sistema mientras se desplaza.

Implementa un sistema de actualización inteligente.

## Seguimiento de ubicación

Utiliza la API de geolocalización del navegador:

navigator.geolocation.watchPosition()

Obtén actualizaciones de ubicación mientras el usuario tenga activo el recorrido.

Configura opciones razonables de precisión, frecuencia y consumo de batería.

No solicites una nueva ubicación mediante acciones manuales constantes.

## Recalcular ruta

El sistema debe actualizar el recorrido cuando:

- El usuario se aleje significativamente de la ruta prevista.
- Se detecte una desviación.
- El usuario agregue una dirección.
- El usuario elimine una dirección.
- El usuario marque un destino como visitado.
- El usuario solicite recalcular manualmente.

No recalcules la ruta en cada actualización GPS.

Implementa:

- Umbral configurable de desviación.
- Control de frecuencia de recálculo.
- Debounce para evitar solicitudes repetidas.
- Cancelación de solicitudes obsoletas.
- Caché de resultados.
- Actualización incremental cuando sea posible.

Si cambia únicamente la ubicación de origen, conserva los destinos pendientes y optimiza nuevamente el recorrido desde la nueva ubicación.

Si se agrega un destino, intégralo a la ruta sin perder los demás destinos.

Si se elimina un destino, actualiza el recorrido restante.

Si se marca una dirección como visitada, no debe volver a aparecer entre los destinos pendientes.

## Rendimiento

Prioriza que las actualizaciones sean rápidas.

Evita:

- Consultas repetitivas a MySQL.
- Geocodificación innecesaria.
- Solicitudes duplicadas a OSRM.
- Recálculos completos cuando no sean necesarios.
- Renderizados innecesarios del mapa.

Implementa consultas asíncronas y mecanismos de caché.

La aplicación debe mantener el último recorrido válido mientras calcula una actualización.

Si el servicio externo falla, conserva la última ruta disponible y muestra una notificación.

---

# 8. INTERFAZ DE USUARIO

Desarrolla una interfaz moderna, sencilla y adaptable a computadores, tabletas y teléfonos móviles.

La pantalla principal debe contener:

## Panel de direcciones

- Campo de búsqueda de direcciones.
- Botón para agregar destino.
- Lista de direcciones registradas.
- Selección múltiple.
- Edición de direcciones.
- Eliminación de direcciones.
- Indicador de destinos seleccionados.

## Panel del mapa

- Mapa interactivo.
- Ubicación actual.
- Marcadores numerados.
- Ruta dibujada.
- Diferenciación visual entre destinos pendientes y visitados.
- Actualización de ubicación.
- Visualización de la ruta restante.

## Panel de recorrido

Mostrar:

- Distancia total.
- Tiempo estimado.
- Cantidad de destinos.
- Próximo destino.
- Destinos visitados.
- Destinos pendientes.

## Controles

- Iniciar recorrido.
- Pausar seguimiento.
- Reanudar recorrido.
- Recalcular ruta.
- Finalizar recorrido.

El diseño debe priorizar la facilidad de uso durante el desplazamiento.

No sobrecargues la interfaz con información innecesaria.

---

# 9. API REST

Organiza los endpoints bajo:

/api/v1/

Implementa como mínimo:

## Direcciones

GET /direcciones

GET /direcciones/{id}

POST /direcciones

PUT /direcciones/{id}

DELETE /direcciones/{id}

GET /direcciones/buscar

## Ubicación

POST /ubicacion/actualizar

GET /ubicacion/actual

## Recorridos

POST /recorridos

GET /recorridos

GET /recorridos/{id}

PUT /recorridos/{id}

DELETE /recorridos/{id}

POST /recorridos/{id}/optimizar

POST /recorridos/{id}/agregar-destino

DELETE /recorridos/{id}/destinos/{direccion_id}

POST /recorridos/{id}/marcar-visitado

POST /recorridos/{id}/recalcular

GET /recorridos/{id}/ruta

Documenta los endpoints utilizando Swagger/OpenAPI de FastAPI.

Utiliza códigos HTTP apropiados, validaciones y respuestas de error consistentes.

---

# 10. SEGURIDAD Y BUENAS PRÁCTICAS

Implementa:

- Variables de entorno.
- Archivo .env.example.
- Validación de entradas.
- Gestión centralizada de excepciones.
- Logging.
- Protección de credenciales.
- Configuración CORS.
- Separación entre modelos ORM y esquemas Pydantic.
- Patrón Repository cuando aporte valor.
- Capa de servicios para la lógica de negocio.

No expongas credenciales de la base de datos ni claves de servicios externos en React.

Solicita autorización para acceder a la ubicación del usuario.

No almacenes información GPS continuamente en la base de datos si no es necesaria para el funcionamiento.

---

# 11. ESTRUCTURA DEL PROYECTO

Organiza el backend de la siguiente manera:

backend/
    app/
        main.py

        api/
            v1/
                routes/
                    direcciones.py
                    ubicaciones.py
                    recorridos.py

        core/
            config.py
            logging.py

        database/
            connection.py
            base.py

        models/
            direccion.py
            recorrido.py
            recorrido_direccion.py
            cache_geografico.py
            cache_rutas.py

        schemas/
            direccion.py
            recorrido.py
            ubicacion.py

        repositories/
            direccion_repository.py
            recorrido_repository.py

        services/
            geocoding_service.py
            routing_service.py
            optimization_service.py
            location_service.py

        utils/

        tests/

    alembic/
    requirements.txt
    .env.example

frontend/
    src/
        components/
        pages/
        services/
        hooks/
        context/
        utils/
        App.jsx
        main.jsx

README.md

---

# 12. PRUEBAS

Implementa pruebas para:

- Crear direcciones.
- Actualizar direcciones.
- Eliminar direcciones.
- Consultar direcciones almacenadas.
- Recuperar coordenadas desde caché.
- Calcular matrices de distancias.
- Optimizar recorridos.
- Agregar destinos durante un recorrido.
- Eliminar destinos durante un recorrido.
- Marcar destinos como visitados.
- Recalcular rutas desde una nueva ubicación.
- Gestionar errores de los servicios geográficos.

Incluye pruebas de integración para backend y frontend.

---

# 13. METODOLOGÍA DE DESARROLLO

NO intentes construir todo el proyecto en una sola operación.

Trabaja por etapas:

ETAPA 1:
Analizar requisitos, definir arquitectura y diseñar la base de datos.

ETAPA 2:
Crear estructura del backend, conexión MySQL y modelos.

ETAPA 3:
Implementar CRUD de direcciones y pruebas.

ETAPA 4:
Implementar geocodificación y caché geográfica.

ETAPA 5:
Implementar integración con OSRM y matrices de distancias.

ETAPA 6:
Implementar optimización mediante OR-Tools.

ETAPA 7:
Implementar administración de recorridos y actualización dinámica.

ETAPA 8:
Desarrollar frontend React y mapa interactivo.

ETAPA 9:
Integrar frontend y backend.

ETAPA 10:
Ejecutar pruebas, corregir errores y documentar instalación y ejecución.

Al terminar cada etapa:

1. Verifica que el código funcione.
2. Ejecuta las pruebas correspondientes.
3. Corrige los errores encontrados.
4. Documenta lo implementado.
5. Indica qué archivos fueron creados o modificados.
6. Explica qué falta para continuar.

No avances sobre errores pendientes que comprometan la siguiente etapa.

---

# 14. INSTRUCCIÓN INICIAL

Comienza exclusivamente con la ETAPA 1.

Primero inspecciona los archivos existentes.

Después entrega:

1. Análisis funcional.
2. Arquitectura propuesta.
3. Diagrama de componentes.
4. Diseño de base de datos.
5. Diagrama de relaciones.
6. Flujo de optimización.
7. Estrategia de actualización dinámica.
8. Riesgos técnicos y soluciones.

No generes todavía toda la aplicación.

Espera mi aprobación de la arquitectura antes de comenzar la implementación.

El objetivo es construir un producto funcional, no simplemente generar código que parezca correcto.
