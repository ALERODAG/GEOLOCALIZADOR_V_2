export interface Coordenadas {
  latitud: number;
  longitud: number;
}

export interface Direccion {
  id: number;
  nombre: string;
  direccion_original: string;
  direccion_normalizada: string;
  ciudad: string;
  departamento: string | null;
  pais: string;
  latitud: number | null;
  longitud: number | null;
  identificador_geografico: string | null;
  proveedor_geocodificacion: string;
  hash_dedupe: string;
  observaciones: string | null;
  fecha_creacion: string;
  activo: boolean;
  orden_visita: number | null;
}

export interface DestinoRecorrido {
  direccion_id: number;
  nombre: string;
  direccion_original: string;
  latitud: number | null;
  longitud: number | null;
  orden_visita: number;
  estado_visita: "pendiente" | "en_curso" | "visitado";
  es_siguiente: boolean;
}

export interface RecorridoState {
  recorrido_id: number;
  nombre: string;
  estado: "borrador" | "planificado" | "en_curso" | "pausado" | "finalizado";
  origen: Coordenadas;
  destinos: DestinoRecorrido[];
  version: number;
  ruta_estimada: boolean;
  geometria: string | null; // GeoJSON string
  distancia_total_km: number | null;
  tiempo_estimado_minutos: number | null;
  fecha_ultima_actualizacion: string;
}

export interface BusquedaResult {
  id: number;
  nombre: string;
  direccion: string;
  latitud: number;
  longitud: number;
}

export interface Geolocalizacion {
  latitud: number;
  longitud: number;
  precision_metros: number;
}

export interface RutaCalculada {
  orden: number[];
  distancia_metros: number;
  duracion_segundos: number;
  heuristica: boolean;
}