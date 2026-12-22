import type { Direccion, DestinoRecorrido, RecorridoState, BusquedaResult, Geolocalizacion, RutaCalculada } from "../types";

const API_BASE = "/api/v1";

export interface AddressSearchResult {
  id: number;
  nombre: string;
  direccion: string;
  ciudad: string;
  departamento: string | null;
  pais: string;
  latitud: number;
  longitud: number;
}

export const fetchAddresses = async (
  query?: string,
  page = 1,
  limit = 50
): Promise<{
  items: AddressSearchResult[];
  total: number;
  page: number;
  limit: number;
}> => {
  const params = new URLSearchParams({
    page: String(page),
    limit: String(limit),
  });
  if (query) {
    params.append("q", query);
  }

  const response = await fetch(`${API_BASE}/direcciones${query ? `?q=${query}` : ""}`, {
    method: "GET",
    headers: {
      "Content-Type": "application/json",
    },
  });

  if (!response.ok) {
    throw new Error("Error al cargar direcciones");
  }

  return response.json();
};

export const createAddress = async (data: {
  nombre: string;
  direccion_original: string;
  ciudad?: string;
  departamento?: string;
  pais?: string;
}): Promise<Direccion> => {
  const response = await fetch(`${API_BASE}/direcciones`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(data),
  });

  if (!response.ok) {
    throw new Error("Error al crear dirección");
  }

  return response.json();
};

export const updateAddress = async (
  id: number,
  data: Partial<Direccion>
): Promise<Direccion> => {
  const response = await fetch(`${API_BASE}/direcciones/${id}`, {
    method: "PUT",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(data),
  });

  if (!response.ok) {
    throw new Error("Error al actualizar dirección");
  }

  return response.json();
};

export const deleteAddress = async (id: number): Promise<void> => {
  const response = await fetch(`${API_BASE}/direcciones/${id}`, {
    method: "DELETE",
  });

  if (!response.ok) {
    throw new Error("Error al eliminar dirección");
  }
};

export const fetchCurrentLocation = async (): Promise<Geolocalizacion> => {
  const response = await fetch(`${API_BASE}/ubicacion/actual`, {
    method: "GET",
    headers: {
      "Content-Type": "application/json",
    },
  });

  if (!response.ok) {
    throw new Error("Error al obtener ubicación actual");
  }

  return response.json();
};

export const updateCurrentLocation = async (data: {
  latitud: number;
  longitud: number;
}): Promise<Geolocalizacion> => {
  const response = await fetch(`${API_BASE}/ubicacion/actualizar`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(data),
  });

  if (!response.ok) {
    throw new Error("Error al actualizar ubicación");
  }

  return response.json();
};

export const createRecorrido = async (data: {
  nombre: string;
  origen_latitud: number;
  origen_longitud: number;
}): Promise<RecorridoState> => {
  const response = await fetch(`${API_BASE}/recorridos`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(data),
  });

  if (!response.ok) {
    throw new Error("Error al crear recorrido");
  }

  return response.json();
};

export const fetchRecorridos = async (): Promise<RecorridoState[]> => {
  const response = await fetch(`${API_BASE}/recorridos`, {
    method: "GET",
    headers: {
      "Content-Type": "application/json",
    },
  });

  if (!response.ok) {
    throw new Error("Error al cargar recorridos");
  }

  return response.json();
};

export const fetchRecorrido = async (recorridoId: number): Promise<RecorridoState> => {
  const response = await fetch(`${API_BASE}/recorridos/${recorridoId}`, {
    method: "GET",
    headers: {
      "Content-Type": "application/json",
    },
  });

  if (!response.ok) {
    throw new Error("Error al cargar recorrido");
  }

  return response.json();
};

export const optimizeRecorrido = async (
  recorridoId: number,
  ubicacion?: { latitud: number; longitud: number }
): Promise<RutaCalculada> => {
  const response = await fetch(`${API_BASE}/recorridos/${recorridoId}/optimizar`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(ubicacion || {}),
  });

  if (!response.ok) {
    throw new Error("Error al optimizar recorrido");
  }

  return response.json();
};

export const addDestino = async (
  recorridoId: number,
  data: {
    direccion_id: number;
    ubicacion?: { latitud: number; longitud: number };
    version_esperada?: number;
  }
): Promise<RutaCalculada> => {
  const response = await fetch(`${API_BASE}/recorridos/${recorridoId}/agregar-destino`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(data),
  });

  if (!response.ok) {
    throw new Error("Error al agregar destino");
  }

  return response.json();
};

export const removeDestino = async (
  recorridoId: number,
  direccionId: number
): Promise<RutaCalculada> => {
  const response = await fetch(`${API_BASE}/recorridos/${recorridoId}/destinos/${direccionId}`, {
    method: "DELETE",
    headers: {
      "Content-Type": "application/json",
    },
  });

  if (!response.ok) {
    throw new Error("Error al eliminar destino");
  }

  return response.json();
};

export const markVisitado = async (
  recorridoId: number,
  direccionId: number
): Promise<RutaCalculada> => {
  const response = await fetch(`${API_BASE}/recorridos/${recorridoId}/marcar-visitado`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ direccion_id: direccionId }),
  });

  if (!response.ok) {
    throw new Error("Error al marcar destino como visitado");
  }

  return response.json();
};

export const recalculateRecorrido = async (
  recorridoId: number,
  ubicacion?: { latitud: number; longitud: number }
): Promise<RutaCalculada> => {
  const response = await fetch(`${API_BASE}/recorridos/${recorridoId}/recalcular`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(ubicacion || {}),
  });

  if (!response.ok) {
    throw new Error("Error al recalcular recorrido");
  }

  return response.json();
};

export const fetchRutaActual = async (recorridoId: number) => {
  const response = await fetch(`${API_BASE}/recorridos/${recorridoId}/ruta`, {
    method: "GET",
    headers: {
      "Content-Type": "application/json",
    },
  });

  if (!response.ok) {
    throw new Error("Error al cargar ruta");
  }

  return response.json();
};