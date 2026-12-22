/**
 * Servicio de IndexedDB para persistencia local de rutas y direcciones.
 * Las operaciones son asíncronas y el dato persiste entre recargas del navegador.
 */

/**
 * Nombre de la base de datos IndexedDB.
 */
const DB_NAME = "ruta-residencial";

/**
 * Nombres de los almacenes (object stores).
 */
const STORE_DIRECCIONES = "direcciones";
const STORE_RECORRIDOS = "recorridos";

const DB_VERSION = 1;

/**
 * Tipos para el almacenamiento en IndexedDB.
 */

/**
 * Almacenamiento de una dirección.
 */
type AlmacenamientoDireccion = {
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
};

/**
 * Almacenamiento de un destino en un recorrido.
 */
type AlmacenamientoDestino = {
  direccion_id: number;
  nombre: string;
  direccion_original: string;
  latitud: number | null;
  longitud: number | null;
  orden_visita: number;
  estado_visita: "pendiente" | "en_curso" | "visitado";
  es_siguiente: boolean;
};

/**
 * Almacenamiento de un recorrido.
 */
type AlmacenamientoRecorrido = {
  recorrido_id: number;
  nombre: string;
  estado: "borrador" | "planificado" | "en_curso" | "pausado" | "finalizado";
  origen_latitud: number;
  origen_longitud: number;
  destinos: AlmacenamientoDestino[];
  version: number;
  geometria: string | null;
  distancia_total_km: number | null;
  tiempo_estimado_minutos: number | null;
  fecha_ultima_actualizacion: string;
};

/**
 * Inicializa la base de datos IndexedDB y crea los almacenes necesarios.
 * @returns {Promise<IDBDatabase>} La base de datos abierta
 */
export function initIndexedDB(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, DB_VERSION);

    request.onupgradeneeded = (event: IDBVersionChangeEvent) => {
      const db = (event.target as IDBRequest).result;

      if (!db.objectStoreNames.contains(STORE_DIRECCIONES)) {
        db.createObjectStore(STORE_DIRECCIONES, { keyPath: "id", autoIncrement: true });
      }

      if (!db.objectStoreNames.contains(STORE_RECORRIDOS)) {
        db.createObjectStore(STORE_RECORRIDOS, { keyPath: "recorrido_id" });
      }
    };

    request.onsuccess = () => {
      // Verificar que event.target existe antes de acceder a .result
      if (event.target) {
        resolve((event.target as any).result);
      } else {
        reject(new Error("Event target is undefined"));
      }
    };

    request.onerror = () => {
      // Verificar que event.target existe
      const target = event.target as any;
      if (target?.error) {
        reject(new Error("Error al abrir IndexedDB: " + target.error));
      } else {
        reject(new Error("Error al abrir IndexedDB: error desconocido"));
      }
    };
  });
}

/**
 * Verifica si IndexedDB está disponible en el entorno actual.
 */
export function indexedDBDisponible(): boolean {
  return typeof indexedDB !== "undefined";
}

/**
 * Guarda una dirección en IndexedDB.
 * @param {AlmacenamientoDireccion} direccion - La dirección a guardar
 * @returns {Promise<number>} El ID de la dirección guardada
 */
export function guardarDireccionIndexedDB(direccion: AlmacenamientoDireccion): Promise<number> {
  return new Promise((resolve, reject) => {
    if (!indexedDBDisponible()) {
      reject(new Error("IndexedDB no disponible"));
      return;
    }

    initIndexedDB().then((db) => {
      const transaction = db.transaction([STORE_DIRECCIONES], "readwrite");
      const store = transaction.objectStore(STORE_DIRECCIONES);

      const request = store.add(direccion);
      request.onsuccess = () => resolve(request.result as number);
      request.onerror = () => reject(new Error("Error al guardar dirección"));
      transaction.oncomplete = () => console.log("Dirección guardada en IndexedDB");
    }).catch(reject);
  });
}

/**
 * Obtiene todas las direcciones de IndexedDB.
 * @returns {Promise<AlmacenamientoDireccion[]>} Las direcciones almacenadas
 */
export function obtenerDireccionesIndexedDB(): Promise<AlmacenamientoDireccion[]> {
  return new Promise((resolve, reject) => {
    if (!indexedDBDisponible()) {
      reject(new Error("IndexedDB no disponible"));
      return;
    }

    initIndexedDB().then((db) => {
      const transaction = db.transaction([STORE_DIRECCIONES], "readonly");
      const store = transaction.objectStore(STORE_DIRECCIONES);
      const request = store.getAll();

      request.onsuccess = () => resolve(request.result as AlmacenamientoDireccion[]);
      request.onerror = () => reject(new Error("Error al obtener direcciones"));
    }).catch(reject);
  });
}

/**
 * Actualiza una dirección en IndexedDB.
 * @param {number} id - El ID de la dirección a actualizar
 * @param {Partial<AlmacenamientoDireccion>} datos - Los datos actualizados
 * @returns {Promise<void>}
 */
export function actualizarDireccionIndexedDB(id: number, datos: Partial<AlmacenamientoDireccion>): Promise<void> {
  return new Promise((resolve, reject) => {
    if (!indexedDBDisponible()) {
      reject(new Error("IndexedDB no disponible"));
      return;
    }

    initIndexedDB().then((db) => {
      const transaction = db.transaction([STORE_DIRECCIONES], "readwrite");
      const store = transaction.objectStore(STORE_DIRECCIONES);

      const existente = store.get(id);
      existente.onsuccess = () => {
        const direccion = existente.result;
        if (direccion) {
          Object.assign(direccion, datos);
          const request = store.put(direccion);
          request.onsuccess = () => resolve();
          request.onerror = () => reject(new Error("Error al actualizar dirección"));
        } else {
          reject(new Error("Dirección no encontrada"));
        }
      };
      existente.onerror = () => reject(new Error("Error al obtener dirección"));
      transaction.oncomplete = () => console.log("Dirección actualizada en IndexedDB");
    }).catch(reject);
  });
}

/**
 * Elimina una dirección de IndexedDB.
 * @param {number} id - El ID de la dirección a eliminar
 * @returns {Promise<void>}
 */
export function eliminarDireccionIndexedDB(id: number): Promise<void> {
  return new Promise((resolve, reject) => {
    if (!indexedDBDisponible()) {
      reject(new Error("IndexedDB no disponible"));
      return;
    }

    initIndexedDB().then((db) => {
      const transaction = db.transaction([STORE_DIRECCIONES], "readwrite");
      const store = transaction.objectStore(STORE_DIRECCIONES);
      const request = store.delete(id);

      request.onsuccess = () => resolve();
      request.onerror = () => reject(new Error("Error al eliminar dirección"));
      transaction.oncomplete = () => console.log("Dirección eliminada de IndexedDB");
    }).catch(reject);
  });
}

/**
 * Limpia todas las direcciones de IndexedDB.
 * @returns {Promise<void>}
 */
export function limpiarDireccionesIndexedDB(): Promise<void> {
  return new Promise((resolve, reject) => {
    if (!indexedDBDisponible()) {
      reject(new Error("IndexedDB no disponible"));
      return;
    }

    initIndexedDB().then((db) => {
      const transaction = db.transaction([STORE_DIRECCIONES], "readwrite");
      const store = transaction.objectStore(STORE_DIRECCIONES);
      const request = store.clear();

      request.onsuccess = () => resolve();
      request.onerror = () => reject(new Error("Error al limpiar direcciones"));
      transaction.oncomplete = () => console.log("Direcciones limpiadas de IndexedDB");
    }).catch(reject);
  });
}

/**
 * Guarda un recorrido en IndexedDB.
 * @param {AlmacenamientoRecorrido} recorrido - El recorrido a guardar
 * @returns {Promise<number>} El ID del recorrido guardado
 */
export function guardarRecorridoIndexedDB(recorrido: AlmacenamientoRecorrido): Promise<number> {
  return new Promise((resolve, reject) => {
    if (!indexedDBDisponible()) {
      reject(new Error("IndexedDB no disponible"));
      return;
    }

    initIndexedDB().then((db) => {
      const transaction = db.transaction([STORE_RECORRIDOS], "readwrite");
      const store = transaction.objectStore(STORE_RECORRIDOS);

      const request = store.add(recorrido);
      request.onsuccess = () => resolve(request.result as number);
      request.onerror = () => reject(new Error("Error al guardar recorrido"));
      transaction.oncomplete = () => console.log("Recorrido guardado en IndexedDB");
    }).catch(reject);
  });
}

/**
 * Obtiene un recorrido de IndexedDB por su ID.
 * @param {number} recorridoId - El ID del recorrido
 * @returns {Promise<AlmacenamientoRecorrido | null>} El recorrido o null si no existe
 */
export function obtenerRecorridoIndexedDB(recorridoId: number): Promise<AlmacenamientoRecorrido | null> {
  return new Promise((resolve, reject) => {
    if (!indexedDBDisponible()) {
      reject(new Error("IndexedDB no disponible"));
      return;
    }

    initIndexedDB().then((db) => {
      const transaction = db.transaction([STORE_RECORRIDOS], "readonly");
      const store = transaction.objectStore(STORE_RECORRIDOS);
      const request = store.get(recorridoId);

      request.onsuccess = () => resolve(request.result as AlmacenamientoRecorrido | null);
      request.onerror = () => reject(new Error("Error al obtener recorrido"));
    }).catch(reject);
  });
}

/**
 * Obtiene todos los recorridos de IndexedDB.
 * @returns {Promise<AlmacenamientoRecorrido[]>} Los recorridos almacenados
 */
export function obtenerRecorridosIndexedDB(): Promise<AlmacenamientoRecorrido[]> {
  return new Promise((resolve, reject) => {
    if (!indexedDBDisponible()) {
      reject(new Error("IndexedDB no disponible"));
      return;
    }

    initIndexedDB().then((db) => {
      const transaction = db.transaction([STORE_RECORRIDOS], "readonly");
      const store = transaction.objectStore(STORE_RECORRIDOS);
      const request = store.getAll();

      request.onsuccess = () => resolve(request.result as AlmacenamientoRecorrido[]);
      request.onerror = () => reject(new Error("Error al obtener recorridos"));
    }).catch(reject);
  });
}

/**
 * Elimina un recorrido de IndexedDB.
 * @param {number} recorridoId - El ID del recorrido a eliminar
 * @returns {Promise<void>}
 */
export function eliminarRecorridoIndexedDB(recorridoId: number): Promise<void> {
  return new Promise((resolve, reject) => {
    if (!indexedDBDisponible()) {
      reject(new Error("IndexedDB no disponible"));
      return;
    }

    initIndexedDB().then((db) => {
      const transaction = db.transaction([STORE_RECORRIDOS], "readwrite");
      const store = transaction.objectStore(STORE_RECORRIDOS);
      const request = store.delete(recorridoId);

      request.onsuccess = () => resolve();
      request.onerror = () => reject(new Error("Error al eliminar recorrido"));
      transaction.oncomplete = () => console.log("Recorrido eliminado de IndexedDB");
    }).catch(reject);
  });
}

/**
 * Limpia todos los recorridos de IndexedDB.
 * @returns {Promise<void>}
 */
export function limpiarRecorridosIndexedDB(): Promise<void> {
  return new Promise((resolve, reject) => {
    if (!indexedDBDisponible()) {
      reject(new Error("IndexedDB no disponible"));
      return;
    }

    initIndexedDB().then((db) => {
      const transaction = db.transaction([STORE_RECORRIDOS], "readwrite");
      const store = transaction.objectStore(STORE_RECORRIDOS);
      const request = store.clear();

      request.onsuccess = () => resolve();
      request.onerror = () => reject(new Error("Error al limpiar recorridos"));
      transaction.oncomplete = () => console.log("Recorridos limpiados de IndexedDB");
    }).catch(reject);
  });
}

/**
 * Obtiene la última ubicación guardada de IndexedDB.
 * @returns {Promise<AlmacenamientoDireccion | null>} La última ubicación o null
 */
export function obtenerUltimaUbicacionIndexedDB(): Promise<AlmacenamientoDireccion | null> {
  return obtenerDireccionesIndexedDB().then((direcciones) => {
    if (direcciones.length === 0) return null;
    // Retornar la más reciente (última en la lista)
    const ultima = direcciones[direcciones.length - 1];
    return {
      ...ultima,
    } as AlmacenamientoDireccion;
  });
}export type { AlmacenamientoDireccion, AlmacenamientoDestino, AlmacenamientoRecorrido }
