import axios from "axios";

export function normalizarError(error) {
  if (error?.response?.data?.error) {
    const detalle = error.response.data.error;
    const normalizado = new Error(
      detalle.mensaje || "No fue posible completar la solicitud.",
    );
    normalizado.codigo = detalle.codigo;
    normalizado.detalles = detalle.detalles;
    normalizado.requestId = detalle.request_id;
    normalizado.status = error.response.status;
    normalizado.cause = error;
    return normalizado;
  }

  if (error?.code === "ERR_CANCELED" || error?.name === "CanceledError") {
    const cancelado = new Error("Solicitud cancelada.");
    cancelado.codigo = "SOLICITUD_CANCELADA";
    cancelado.cancelada = true;
    return cancelado;
  }

  if (error instanceof Error) {
    return error;
  }

  return new Error("Error inesperado de comunicación con el servidor.");
}

const apiUrlConfigurada = (import.meta.env.VITE_API_URL || "/api/v1").replace(/\/+$/, "");
const baseURL = apiUrlConfigurada.endsWith("/api/v1")
  ? apiUrlConfigurada
  : `${apiUrlConfigurada}/api/v1`;

export const api = axios.create({
  baseURL,
  timeout: 45000,
  headers: { "Content-Type": "application/json" },
});

api.interceptors.response.use(
  (respuesta) => respuesta,
  (error) => Promise.reject(normalizarError(error)),
);

export const direccionesApi = {
  listar: ({ q, page = 1, limit = 200, activo = true, signal } = {}) =>
    api.get("/direcciones", {
      params: { q: q || undefined, page, limit, activo },
      signal,
    }),
  buscar: (q, { page = 1, limit = 200, signal } = {}) =>
    api.get("/direcciones/buscar", {
      params: { q, page, limit },
      signal,
    }),
  obtener: (id, { signal } = {}) => api.get(`/direcciones/${id}`, { signal }),
  crear: (datos) => api.post("/direcciones", datos),
  actualizar: (id, datos) => api.put(`/direcciones/${id}`, datos),
  eliminar: (id) => api.delete(`/direcciones/${id}`),
  limpiar: () => api.delete("/direcciones"),
};

export const conjuntosApi = {
  buscar: (q, { etapa, limit = 12, signal } = {}) =>
    api.get("/conjuntos", {
      params: { q: q || undefined, etapa, limit },
      signal,
    }),
};

export const recorridosApi = {
  listar: ({ signal } = {}) => api.get("/recorridos", { signal }),
  obtener: (id, { signal } = {}) => api.get(`/recorridos/${id}`, { signal }),
  crear: (datos) => api.post("/recorridos", datos),
  actualizar: (id, datos) => api.put(`/recorridos/${id}`, datos),
  eliminar: (id) => api.delete(`/recorridos/${id}`),
  optimizar: (id, datos = {}, { signal } = {}) =>
    api.post(`/recorridos/${id}/optimizar`, datos, { signal }),
  recalcular: (id, datos = {}, { signal } = {}) =>
    api.post(`/recorridos/${id}/recalcular`, datos, { signal }),
  agregarDestino: (id, datos, { signal } = {}) =>
    api.post(`/recorridos/${id}/agregar-destino`, datos, { signal }),
  eliminarDestino: (id, direccionId, datos = {}, { signal } = {}) =>
    api.delete(`/recorridos/${id}/destinos/${direccionId}`, {
      data: datos,
      signal,
    }),
  marcarVisitado: (id, datos, { signal } = {}) =>
    api.post(`/recorridos/${id}/marcar-visitado`, datos, { signal }),
  obtenerRuta: (id, { signal } = {}) =>
    api.get(`/recorridos/${id}/ruta`, { signal }),
};

export const ubicacionApi = {
  actualizar: (datos) => api.post("/ubicacion/actualizar", datos),
  actual: ({ recorridoId, signal } = {}) =>
    api.get("/ubicacion/actual", {
      params: { recorrido_id: recorridoId || undefined },
      signal,
    }),
};

export default api;
