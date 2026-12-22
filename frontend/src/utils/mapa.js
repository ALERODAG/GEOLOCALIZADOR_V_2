import { haversineMetros } from "./geo";

export const INCREMENTO_ZOOM = 0.3;
export const DISTANCIA_MINIMA_RUMBO_METROS = 5;

export function zoomParaUbicacion(zoomActual, maxZoom = 19) {
  const zoom = Number.isFinite(Number(zoomActual)) ? Number(zoomActual) : 13;
  const limite = Number.isFinite(Number(maxZoom)) ? Number(maxZoom) : 19;
  return Math.min(limite, zoom * (1 + INCREMENTO_ZOOM));
}

const aRadianes = (grados) => (grados * Math.PI) / 180;

export function normalizarRumbo(rumbo) {
  const valor = Number(rumbo);
  if (!Number.isFinite(valor)) {
    return 0;
  }
  return ((valor % 360) + 360) % 360;
}

export function rumboEntrePuntos([lat1, lon1], [lat2, lon2]) {
  const lat1Rad = aRadianes(lat1);
  const lat2Rad = aRadianes(lat2);
  const deltaLon = aRadianes(lon2 - lon1);
  const y = Math.sin(deltaLon) * Math.cos(lat2Rad);
  const x =
    Math.cos(lat1Rad) * Math.sin(lat2Rad) -
    Math.sin(lat1Rad) * Math.cos(lat2Rad) * Math.cos(deltaLon);
  return normalizarRumbo((Math.atan2(y, x) * 180) / Math.PI);
}

export function rumboSegunMovimiento(anterior, actual, precisionMetros = 0) {
  const desde = anterior
    ? [Number(anterior.latitud), Number(anterior.longitud)]
    : null;
  const hasta = actual
    ? [Number(actual.latitud), Number(actual.longitud)]
    : null;
  if (
    !desde ||
    !hasta ||
    !desde.every(Number.isFinite) ||
    !hasta.every(Number.isFinite)
  ) {
    return null;
  }

  const distancia = haversineMetros(desde, hasta);
  const minimo = Math.max(
    DISTANCIA_MINIMA_RUMBO_METROS,
    Number(precisionMetros) || 0,
  );
  if (distancia < minimo) {
    return null;
  }
  return rumboEntrePuntos(desde, hasta);
}

export function interpolarRumbo(actual, objetivo, factor = 0.5) {
  const origen = normalizarRumbo(actual);
  const destino = normalizarRumbo(objetivo);
  const diferencia = ((destino - origen + 540) % 360) - 180;
  const avance = Math.min(1, Math.max(0, Number(factor) || 0));
  return normalizarRumbo(origen + diferencia * avance);
}
