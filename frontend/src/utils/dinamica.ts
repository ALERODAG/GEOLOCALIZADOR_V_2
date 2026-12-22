/**
 * Utility functions for dynamic route updating.
 * Implementa debounce, control de solicitudes y caché.
 */

/**
 * Crea una función con debounce.
 * @param {Function} func - La función a debounceear
 * @param {number} wait - Tiempo de espera en milisegundos
 * @returns {Function} Función debounceeada
 */
import * as React from "react";

export function debounce<T extends (...args: any[]) => any>(
  func: T,
  wait: number,
): (...args: Parameters<T>) => void {
  let timeoutId: number;

  return function executedFunction(...args: Parameters<T>) {
    clearTimeout(timeoutId);
    timeoutId = setTimeout(() => func(...args), wait);
  };
}

/**
 * Crea un controlador de abortos para solicitudes HTTP.
 * Returns an AbortController and a cleanup function.
 */
export function crearControladorAborto() {
  const controller = new AbortController();
  return { controller, abort: () => controller.abort() };
}

/**
 * Memoiza los resultados de una búsqueda por un tiempo determinado.
 * @param {Function} fetcher - La función fetcher asíncrona
 * @param {number} ttlMs - Tiempo de vida en milisegundos
 * @returns {Function} Función memoizada con caché
 */
export function crearCacheador(
  fetcher: (...args: any[]) => Promise<any>,
  ttlMs: number,
) {
  let cached: { data: any; timestamp: number } | null = null;

  return async function (...args: any[]) {
    const ahora = Date.now();

    // Retornar caché si es válido
    if (cached && ahora - cached.timestamp < ttlMs) {
      return cached.data;
    }

    // Solicitar nuevos datos
    const data = await fetcher(...args);
    cached = { data, timestamp: ahora };
    return data;
  };
}

/**
 * Estados para la actualización dinámica de rutas.
 */
export type EstadoActualizacionRuta =
  | "idle"
  | "actualizando"
  | "error"
  | "exitoso";

/**
 * Hook para gestionar la actualización dinámica de rutas.
 * Implementa:
 * - Debounce para evitar recálculos continuos
 * - Control de abortos para cancelar solicitudes obsoletas
 * - Caché de búsquedas
 * - Indicadores de carga
 * - Recuperación de la última ruta válida
 * @param {object} options - Opciones del hook
 * @param {number} options.debounceMs - Tiempo de debounce en ms (default: 500)
 * @param {number} options.minIntervalMs - Intervalo mínimo entre actualizaciones (default: 1000)
 * @param {Function} options.onUpdate - Callback cuando la ruta se actualiza
 * @param {Function} options.onError - Callback cuando hay un error
 * @returns {object} Estado y controladores
 */
export function useActualizacionDinamicaRuta({
  debounceMs = 500,
  minIntervalMs = 1000,
  onUpdate,
  onError,
}: {
  debounceMs?: number;
  minIntervalMs?: number;
  onUpdate?: (...args: any[]) => void;
  onError?: (error: Error) => void;
}) {
  const [estado, setEstado] = React.useState<EstadoActualizacionRuta>("idle");
  const [cargando, setCargando] = React.useState(false);

  const ultimoTiempoRef = React.useRef(Date.now());
  const ultimoDebounceRef = React.useRef<number | null>(null);
  const controladorAbortoRef = React.useRef<{ controller: AbortController } | null>(null);

  const actualizarRuta = React.useCallback(
    async (fn: () => Promise<any>) => {
      // Verificar intervalo mínimo
      const ahora = Date.now();
      if (ahora - ultimoTiempoRef.current < minIntervalMs) {
        return; // Demasiado pronto, no recalcular
      }
      ultimoTiempoRef.current = ahora;

      setEstado("actualizando");
      setCargando(true);

      // Cancelar solicitud anterior si existe
      if (controladorAbortoRef.current) {
        controladorAbortoRef.current.controller.abort();
      }

      const nuevoControlador = crearControladorAborto();
      controladorAbortoRef.current = nuevoControlador;

      try {
        const senal = nuevoControlador.controller.signal;
        if (senal.aborted) {
          return;
        }

        const resultadoFn = await fn();
        setEstado("exitoso");
        onUpdate?.(resultadoFn);
      } catch (error: any) {
        // Verificar si el error fue por aborto (ignorarlo)
        if (error.name !== "AbortError" && error.name !== "InvalidStateError") {
          setEstado("error");
          onError?.(error);
        }
      } finally {
        setCargando(false);
        // Esperar antes de permitir la próxima actualización
        await new Promise((resolve) => setTimeout(resolve, minIntervalMs));
        setEstado("idle");
      }
    },
    [debounceMs, minIntervalMs, onUpdate, onError],
  );

  const programarActualizacion = React.useCallback(
    async (fn: () => Promise<any>) => {
      // Limpiar timeout anterior
      if (ultimoDebounceRef.current !== null) {
        clearTimeout(ultimoDebounceRef.current);
      }

      // Programar nueva actualización con debounce
      ultimoDebounceRef.current = setTimeout(() => {
        actualizarRuta(fn);
      }, debounceMs);
    },
    [debounceMs, actualizarRuta],
  );

  // Limpiar al desmontar
  React.useEffect(() => {
    return () => {
      if (ultimoDebounceRef.current !== null) {
        clearTimeout(ultimoDebounceRef.current);
      }
      if (controladorAbortoRef.current) {
        controladorAbortoRef.current.controller.abort();
      }
    };
  }, []);

  return {
    estado,
    cargando,
    actualizarRuta,
    programarActualizacion,
    reiniciar: () => setEstado("idle"),
  };
}

/**
 * Verifica si hay una conexión a internet activa.
 * Usa la API navigator.onLine.
 * @returns {boolean} true si hay conexión, false si no
 */
export function hayConexionInternet(): boolean {
  return typeof navigator !== "undefined" ? navigator.onLine : true;
}

/**
 * Obtiene la última ruta guardada en localStorage.
 * @param {string} key - La clave de almacenamiento
 * @returns {object | null} La última ruta o null
 */
export function obtenerUltimaRutaGuardada(key: string = "ultima-ruta"): any {
  try {
    if (typeof window !== "undefined" && window.localStorage) {
      const datos = window.localStorage.getItem(key);
      return datos ? JSON.parse(datos) : null;
    }
    return null;
  } catch (error) {
    console.error("Error al obtener ruta guardada:", error);
    return null;
  }
}

/**
 * Guarda la última ruta en localStorage.
 * @param {object} ruta - Los datos de la ruta
 * @param {string} key - La clave de almacenamiento
 */
export function guardarUltimaRuta(ruta: any, key: string = "ultima-ruta"): void {
  try {
    if (typeof window !== "undefined" && window.localStorage) {
      window.localStorage.setItem(key, JSON.stringify(ruta));
    }
  } catch (error) {
    console.error("Error al guardar ruta:", error);
  }
}