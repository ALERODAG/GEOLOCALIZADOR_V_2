const RADIO_TIERRA_METROS = 6371000;

const aRadianes = (grados) => (grados * Math.PI) / 180;

export function haversineMetros([lat1, lon1], [lat2, lon2]) {
  const dLat = aRadianes(lat2 - lat1);
  const dLon = aRadianes(lon2 - lon1);
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(aRadianes(lat1)) * Math.cos(aRadianes(lat2)) * Math.sin(dLon / 2) ** 2;
  return 2 * RADIO_TIERRA_METROS * Math.asin(Math.min(1, Math.sqrt(a)));
}

function aPlanoLocal([lat, lon], latReferencia, lonReferencia) {
  const metrosPorGradoLat = 110540;
  const metrosPorGradoLon = 111320 * Math.cos(aRadianes(latReferencia));
  return {
    x: (lon - lonReferencia) * metrosPorGradoLon,
    y: (lat - latReferencia) * metrosPorGradoLat,
  };
}

export function distanciaPuntoASegmentoMetros(punto, inicio, fin) {
  const [latRef, lonRef] = inicio;
  const p = aPlanoLocal(punto, latRef, lonRef);
  const a = { x: 0, y: 0 };
  const b = aPlanoLocal(fin, latRef, lonRef);
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const largoCuadrado = dx * dx + dy * dy;

  if (largoCuadrado === 0) {
    return Math.hypot(p.x, p.y);
  }

  const t = Math.max(0, Math.min(1, (p.x * dx + p.y * dy) / largoCuadrado));
  return Math.hypot(p.x - t * dx, p.y - t * dy);
}

function proyectarEnSegmento(punto, inicio, fin) {
  const [latRef, lonRef] = inicio;
  const p = aPlanoLocal(punto, latRef, lonRef);
  const b = aPlanoLocal(fin, latRef, lonRef);
  const dx = b.x;
  const dy = b.y;
  const largoCuadrado = dx * dx + dy * dy;

  if (largoCuadrado === 0) {
    return { punto: [...inicio], t: 0 };
  }

  const t = Math.max(0, Math.min(1, (p.x * dx + p.y * dy) / largoCuadrado));
  return {
    punto: [
      inicio[0] + (fin[0] - inicio[0]) * t,
      inicio[1] + (fin[1] - inicio[1]) * t,
    ],
    t,
  };
}

export function recortarRutaRestante(posiciones, punto) {
  if (!Array.isArray(posiciones) || posiciones.length === 0) {
    return [];
  }
  if (!Array.isArray(punto) || posiciones.length === 1) {
    return posiciones.slice();
  }

  let mejor = null;
  for (let indice = 1; indice < posiciones.length; indice += 1) {
    const inicio = posiciones[indice - 1];
    const fin = posiciones[indice];
    const distancia = distanciaPuntoASegmentoMetros(punto, inicio, fin);
    if (!mejor || distancia < mejor.distancia) {
      const proyeccion = proyectarEnSegmento(punto, inicio, fin);
      mejor = {
        distancia,
        punto: proyeccion.punto,
        indice,
      };
    }
  }

  if (!mejor) {
    return posiciones.slice();
  }

  const restante = [mejor.punto, ...posiciones.slice(mejor.indice)];
  return restante.filter(
    (actual, indice) =>
      indice === 0 ||
      actual[0] !== restante[indice - 1][0] ||
      actual[1] !== restante[indice - 1][1],
  );
}

export function distanciaAPolilineaMetros(punto, coordenadas) {
  if (!Array.isArray(coordenadas) || coordenadas.length === 0) {
    return Number.POSITIVE_INFINITY;
  }

  const posiciones = coordenadas.map(([lon, lat]) => [lat, lon]);
  if (posiciones.length === 1) {
    return haversineMetros(punto, posiciones[0]);
  }

  let minima = Number.POSITIVE_INFINITY;
  for (let indice = 1; indice < posiciones.length; indice += 1) {
    minima = Math.min(
      minima,
      distanciaPuntoASegmentoMetros(punto, posiciones[indice - 1], posiciones[indice]),
    );
  }
  return minima;
}

export function geojsonAPosiciones(geometria) {
  if (!geometria || !Array.isArray(geometria.coordinates)) {
    return [];
  }
  if (geometria.type === "LineString") {
    return geometria.coordinates.map(([lon, lat]) => [lat, lon]);
  }
  if (geometria.type === "MultiLineString") {
    return geometria.coordinates.flatMap((linea) =>
      linea.map(([lon, lat]) => [lat, lon]),
    );
  }
  return [];
}

export function formatearDistancia(metros) {
  const valor = Number(metros) || 0;
  if (valor < 1000) {
    return `${Math.round(valor)} m`;
  }
  const kilometros = valor / 1000;
  const decimales = kilometros >= 10 ? 0 : 1;
  return `${kilometros.toFixed(decimales).replace(".", ",")} km`;
}

export function formatearDuracion(segundos) {
  const total = Math.max(0, Math.round(Number(segundos) || 0));
  if (total < 60) {
    return `${total} s`;
  }
  const minutos = Math.round(total / 60);
  if (minutos < 60) {
    return `${minutos} min`;
  }
  const horas = Math.floor(minutos / 60);
  const resto = minutos % 60;
  return resto ? `${horas} h ${resto} min` : `${horas} h`;
}

export function formatearFecha(valor) {
  if (!valor) {
    return "Sin fecha";
  }
  const fecha = new Date(valor);
  if (Number.isNaN(fecha.getTime())) {
    return "Sin fecha";
  }
  return new Intl.DateTimeFormat("es-CO", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(fecha);
}

export const ETIQUETAS_ESTADO = {
  borrador: "Borrador",
  planificado: "Planificado",
  en_curso: "En curso",
  pausado: "Pausado",
  finalizado: "Finalizado",
  cancelado: "Cancelado",
};

export const ETIQUETAS_MODALIDAD = {
  distancia: "Menor distancia",
  tiempo: "Menor tiempo",
};

export function coordenadasValidas(latitud, longitud) {
  return (
    Number.isFinite(Number(latitud)) &&
    Number.isFinite(Number(longitud)) &&
    Number(latitud) >= -90 &&
    Number(latitud) <= 90 &&
    Number(longitud) >= -180 &&
    Number(longitud) <= 180
  );
}

export function ordenarPorVisita(destinos) {
  return [...(destinos || [])].sort((a, b) => {
    const ordenA = Number(a?.orden_visita);
    const ordenB = Number(b?.orden_visita);
    const valorA = Number.isFinite(ordenA)
      ? ordenA
      : Number.MAX_SAFE_INTEGER;
    const valorB = Number.isFinite(ordenB)
      ? ordenB
      : Number.MAX_SAFE_INTEGER;
    return valorA - valorB;
  });
}
