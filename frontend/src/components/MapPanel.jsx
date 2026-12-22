import { useEffect, useMemo, useRef } from "react";
import { LngLatBounds, Map as MapaLibre, Marker, NavigationControl, Popup } from "maplibre-gl";

import "maplibre-gl/dist/maplibre-gl.css";

import {
  interpolarRumbo,
  rumboSegunMovimiento,
  zoomParaUbicacion,
} from "../utils/mapa";

const ESTILO_OSM = {
  version: 8,
  sources: {
    osm: {
      type: "raster",
      tiles: [
        "https://a.tile.openstreetmap.org/{z}/{x}/{y}.png",
        "https://b.tile.openstreetmap.org/{z}/{x}/{y}.png",
        "https://c.tile.openstreetmap.org/{z}/{x}/{y}.png",
      ],
      tileSize: 256,
      attribution:
        '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
    },
  },
  layers: [
    {
      id: "osm",
      type: "raster",
      source: "osm",
      minzoom: 0,
      maxzoom: 19,
    },
  ],
};

function coordenadaValida(latitud, longitud) {
  return (
    Number.isFinite(latitud) &&
    Number.isFinite(longitud) &&
    Math.abs(latitud) <= 90 &&
    Math.abs(longitud) <= 180
  );
}

function nombreMarcador(nombre) {
  const texto = String(nombre || "").trim();
  const sinPrefijo = texto
    .replace(/^conjunto(?:\s+residencial)?\s+/i, "")
    .trim();
  return sinPrefijo || texto;
}

function crearElementoMarcador({ texto, color, borde, titulo, orden }) {
  const elemento = document.createElement("div");
  elemento.className = "mapa-marcador";
  elemento.title = titulo || "";
  elemento.style.backgroundColor = color;
  if (borde) {
    elemento.style.borderColor = borde;
  }

  const etiqueta = String(texto ?? "");
  const tieneOrden = orden !== null && orden !== undefined && orden !== "";
  if (!tieneOrden && etiqueta.length <= 2) {
    elemento.classList.add("mapa-marcador-corto");
  }

  if (tieneOrden) {
    const insignia = document.createElement("span");
    insignia.className = "mapa-marcador-orden";
    insignia.textContent = String(orden);

    const nombre = document.createElement("span");
    nombre.className = "mapa-marcador-nombre";
    nombre.textContent = etiqueta;

    elemento.append(insignia, nombre);
  } else {
    elemento.textContent = etiqueta;
  }
  return elemento;
}

function crearPopup({ titulo, detalle }) {
  const contenedor = document.createElement("div");
  contenedor.className = "mapa-popup";
  const encabezado = document.createElement("strong");
  encabezado.textContent = titulo;
  contenedor.appendChild(encabezado);
  if (detalle) {
    const parrafo = document.createElement("p");
    parrafo.textContent = detalle;
    contenedor.appendChild(parrafo);
  }
  return contenedor;
}

export function MapPanel({
  direcciones = [],
  origen,
  ruta = null,
  ubicacionActual = null,
  seleccionadas = [],
  onClick,
}) {
  const contenedorRef = useRef(null);
  const mapaRef = useRef(null);
  const marcadoresRef = useRef([]);
  const marcadorUbicacionRef = useRef(null);
  const marcadorOrigenRef = useRef(null);
  const zoomUbicacionRef = useRef(false);
  const ubicacionAnteriorRef = useRef(null);
  const rumboRef = useRef(0);
  const onClickRef = useRef(onClick);
  const firmaAjusteRef = useRef("");
  const rutaIdRef = useRef(null);

  onClickRef.current = onClick;

  const destinosRuta = useMemo(
    () =>
      new Map(
        (ruta?.destinos || []).map((destino) => [
          destino.direccion_id,
          destino,
        ]),
      ),
    [ruta],
  );

  const direccionesVisibles = useMemo(
    () =>
      ruta
        ? direcciones.filter((direccion) => destinosRuta.has(direccion.id))
        : direcciones,
    [direcciones, destinosRuta, ruta],
  );

  useEffect(() => {
    if (!contenedorRef.current || mapaRef.current) {
      return undefined;
    }

    const mapa = new MapaLibre({
      container: contenedorRef.current,
      style: ESTILO_OSM,
      center: [
        origen?.longitud ?? -74.0817,
        origen?.latitud ?? 4.6097,
      ],
      zoom: 13,
    });

    mapa.addControl(new NavigationControl({ showCompass: false }), "top-right");
    mapa.on("click", (evento) => {
      onClickRef.current?.({
        latitud: evento.lngLat.lat,
        longitud: evento.lngLat.lng,
      });
    });

    mapaRef.current = mapa;

    const observador = new ResizeObserver(() => mapa.resize());
    observador.observe(contenedorRef.current);

    return () => {
      observador.disconnect();
      mapa.remove();
      mapaRef.current = null;
      marcadoresRef.current = [];
      marcadorUbicacionRef.current = null;
      marcadorOrigenRef.current = null;
    };
  }, []);

  useEffect(() => {
    const mapa = mapaRef.current;
    if (!mapa) {
      return;
    }

    marcadoresRef.current.forEach((marcador) => marcador.remove());
    marcadoresRef.current = [];

    const agregarMarcador = ({
      latitud,
      longitud,
      texto,
      color,
      borde,
      titulo,
      detalle,
      ancla,
      orden,
    }) => {
      const elemento = crearElementoMarcador({ texto, color, borde, titulo, orden });
      const marcador = new Marker({ element: elemento, anchor: ancla })
        .setLngLat([longitud, latitud])
        .setPopup(new Popup({ offset: 22 }).setDOMContent(crearPopup({ titulo, detalle })))
        .addTo(mapa);
      marcadoresRef.current.push(marcador);
      return marcador;
    };

    const seleccionadasSet = new Set(seleccionadas);
    const ocupadas = new Map();

    direccionesVisibles.forEach((direccion) => {
      const latitud = Number(direccion.latitud);
      const longitud = Number(direccion.longitud);
      if (!coordenadaValida(latitud, longitud)) {
        return;
      }

      const llave = `${latitud.toFixed(6)}|${longitud.toFixed(6)}`;
      const repeticiones = ocupadas.get(llave) || 0;
      ocupadas.set(llave, repeticiones + 1);

      let latitudMarcador = latitud;
      let longitudMarcador = longitud;
      if (repeticiones > 0) {
        const angulo = (Math.PI * 2 * repeticiones) / 6;
        const radio = 0.00025;
        latitudMarcador += Math.sin(angulo) * radio;
        longitudMarcador +=
          (Math.cos(angulo) * radio) / Math.cos((latitud * Math.PI) / 180);
      }

      const destino = destinosRuta.get(direccion.id);
      let color = "#64748b";
      let texto = nombreMarcador(direccion.nombre);
      let orden = null;
      const borde = "#ffffff";

      if (destino) {
        if (destino.estado_visita === "visitado") {
          orden = "✓";
          color = "#10b981";
        } else {
          orden = destino.orden_visita;
          color = destino.es_siguiente ? "#2563eb" : "#f59e0b";
        }
      } else if (seleccionadasSet.has(direccion.id)) {
        color = "#3b82f6";
      }

      agregarMarcador({
        latitud: latitudMarcador,
        longitud: longitudMarcador,
        texto,
        orden,
        color,
        borde,
        titulo: direccion.nombre,
        detalle: [direccion.direccion_original, direccion.ciudad]
          .filter(Boolean)
          .join(" · "),
        ancla: "bottom",
      });
    });

  }, [destinosRuta, direccionesVisibles, seleccionadas]);

  useEffect(() => {
    const mapa = mapaRef.current;
    if (!mapa) {
      return;
    }

    const latitud = Number(origen?.latitud);
    const longitud = Number(origen?.longitud);
    if (!origen || !coordenadaValida(latitud, longitud)) {
      marcadorOrigenRef.current?.remove();
      marcadorOrigenRef.current = null;
      return;
    }

    if (!marcadorOrigenRef.current) {
      const elemento = crearElementoMarcador({
        texto: "IN",
        color: "#0f766e",
        borde: "#ffffff",
        titulo: "Punto de partida",
      });
      marcadorOrigenRef.current = new Marker({
        element: elemento,
        anchor: "bottom",
      })
        .setLngLat([longitud, latitud])
        .setPopup(new Popup({ offset: 22 }))
        .addTo(mapa);
    }

    marcadorOrigenRef.current.setLngLat([longitud, latitud]);
    marcadorOrigenRef.current
      .getPopup()
      ?.setDOMContent(
        crearPopup({
          titulo: "Punto de partida",
          detalle: `${latitud.toFixed(5)}, ${longitud.toFixed(5)}`,
        }),
      );
  }, [origen]);

  useEffect(() => {
    const mapa = mapaRef.current;
    if (!mapa) {
      return;
    }

    const latitud = Number(ubicacionActual?.latitud);
    const longitud = Number(ubicacionActual?.longitud);
    if (
      !ubicacionActual ||
      !coordenadaValida(latitud, longitud)
    ) {
      marcadorUbicacionRef.current?.remove();
      marcadorUbicacionRef.current = null;
      return;
    }

    if (!marcadorUbicacionRef.current) {
      const elemento = crearElementoMarcador({
        texto: "Yo",
        color: "#2563eb",
        borde: "#bfdbfe",
        titulo: "Mi ubicación",
      });
      marcadorUbicacionRef.current = new Marker({
        element: elemento,
        anchor: "center",
      })
        .setLngLat([longitud, latitud])
        .setPopup(new Popup({ offset: 22 }))
        .addTo(mapa);
    }

    marcadorUbicacionRef.current.setLngLat([longitud, latitud]);
    marcadorUbicacionRef.current
      .getPopup()
      ?.setDOMContent(
        crearPopup({
          titulo: "Mi ubicación",
          detalle: `${latitud.toFixed(5)}, ${longitud.toFixed(5)}`,
        }),
      );
  }, [ubicacionActual]);

  useEffect(() => {
    const mapa = mapaRef.current;
    if (!mapa) {
      return undefined;
    }

    const geometria = ruta?.geometria;
    const datos =
      geometria && Array.isArray(geometria.coordinates) && geometria.coordinates.length > 1
        ? {
            type: "Feature",
            properties: {},
            geometry: geometria,
          }
        : null;

    const aplicar = () => {
      const existente = mapa.getSource("ruta-geometria");
      if (!datos) {
        if (existente) {
          if (mapa.getLayer("ruta-linea")) {
            mapa.removeLayer("ruta-linea");
          }
          mapa.removeSource("ruta-geometria");
        }
        rutaIdRef.current = null;
        return;
      }

      if (existente) {
        existente.setData(datos);
        rutaIdRef.current = ruta?.recorrido_id ?? null;
        return;
      }

      mapa.addSource("ruta-geometria", { type: "geojson", data: datos });
      mapa.addLayer({
        id: "ruta-linea",
        type: "line",
        source: "ruta-geometria",
        layout: { "line-cap": "round", "line-join": "round" },
        paint: {
          "line-color": "#2563eb",
          "line-width": 5,
          "line-opacity": 0.85,
        },
      });
      rutaIdRef.current = ruta?.recorrido_id ?? null;
    };

    if (mapa.isStyleLoaded()) {
      aplicar();
      return undefined;
    }

    mapa.once("load", aplicar);
    return () => mapa.off("load", aplicar);
  }, [ruta]);

  useEffect(() => {
    const mapa = mapaRef.current;
    if (!mapa) {
      return;
    }

    const coordenadas = direccionesVisibles
      .filter((direccion) =>
        coordenadaValida(Number(direccion.latitud), Number(direccion.longitud)),
      )
      .map((direccion) => [Number(direccion.longitud), Number(direccion.latitud)]);

    const inicial = origen
      ? [Number(origen.longitud), Number(origen.latitud)]
      : null;

    const firma = coordenadas.map((punto) => punto.join(",")).join("|");
    if (firma === firmaAjusteRef.current) {
      return;
    }
    firmaAjusteRef.current = firma;

    if (coordenadas.length) {
      const limites = new LngLatBounds();
      coordenadas.forEach((punto) => limites.extend(punto));
      if (inicial && coordenadaValida(inicial[1], inicial[0])) {
        limites.extend(inicial);
      }
      mapa.fitBounds(limites, { padding: 60, maxZoom: 15, duration: 700 });
    } else if (inicial && coordenadaValida(inicial[1], inicial[0])) {
      mapa.flyTo({ center: inicial, zoom: 13, duration: 700 });
    }
  }, [direccionesVisibles, origen]);

  useEffect(() => {
    const mapa = mapaRef.current;
    if (!mapa) {
      return;
    }

    const latitud = Number(ubicacionActual?.latitud);
    const longitud = Number(ubicacionActual?.longitud);
    if (
      !ubicacionActual ||
      !coordenadaValida(latitud, longitud)
    ) {
      zoomUbicacionRef.current = false;
      ubicacionAnteriorRef.current = null;
      if (rumboRef.current !== 0) {
        rumboRef.current = 0;
        mapa.easeTo({ bearing: 0, duration: 400 });
      }
      return;
    }

    const posicion = { latitud, longitud };
    const rumbo = rumboSegunMovimiento(
      ubicacionAnteriorRef.current,
      posicion,
      ubicacionActual.precision_metros,
    );
    ubicacionAnteriorRef.current = posicion;
    if (rumbo !== null) {
      rumboRef.current = interpolarRumbo(rumboRef.current, rumbo);
    }

    const zoom = zoomUbicacionRef.current
      ? mapa.getZoom()
      : zoomParaUbicacion(mapa.getZoom(), mapa.getMaxZoom());
    zoomUbicacionRef.current = true;
    mapa.easeTo({
      center: [longitud, latitud],
      zoom,
      bearing: rumboRef.current,
      duration: 500,
    });
  }, [ubicacionActual]);

  const hayPuntos = direccionesVisibles.some((direccion) =>
    coordenadaValida(Number(direccion.latitud), Number(direccion.longitud)),
  );

  return (
    <div className="mapa-marco">
      <div ref={contenedorRef} className="mapa-lienzo" />
      {!hayPuntos ? (
        <div className="mapa-vacio">
          <strong>Sin direcciones geocodificadas</strong>
          <p>Agrega una dirección para verla ubicada en el mapa.</p>
        </div>
      ) : null}
      <div className="mapa-leyenda">
        <span className="mapa-leyenda-item">
          <span className="mapa-punto" style={{ backgroundColor: "#0f766e" }} /> Inicio
        </span>
        <span className="mapa-leyenda-item">
          <span className="mapa-punto" style={{ backgroundColor: "#2563eb" }} /> Yo
        </span>
        <span className="mapa-leyenda-item">
          <span className="mapa-punto" style={{ backgroundColor: "#f59e0b" }} /> Pendiente
        </span>
        <span className="mapa-leyenda-item">
          <span className="mapa-punto" style={{ backgroundColor: "#10b981" }} /> Visitado
        </span>
      </div>
    </div>
  );
}
