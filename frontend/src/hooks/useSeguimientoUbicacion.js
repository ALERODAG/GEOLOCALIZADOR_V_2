import { useCallback, useEffect, useRef } from "react";

import {
  CONFIG_DINAMICA,
  crearPoliticaRecalculo,
} from "../utils/dinamica";
import { haversineMetros } from "../utils/geo";

function mensajeGeolocalizacion(error) {
  if (!error) {
    return "No fue posible obtener la ubicación.";
  }
  if (error.code === 1) {
    return "Permiso de ubicación denegado. Actívalo para seguir la ruta.";
  }
  if (error.code === 2) {
    return "La ubicación no está disponible en este momento.";
  }
  if (error.code === 3) {
    return "La ubicación tardó demasiado en responder.";
  }
  return error.message || "No fue posible obtener la ubicación.";
}

function distanciaADestino(ubicacion, destino) {
  if (!destino) {
    return Number.POSITIVE_INFINITY;
  }
  if (
    destino.latitud === null ||
    destino.latitud === undefined ||
    destino.longitud === null ||
    destino.longitud === undefined
  ) {
    return Number.POSITIVE_INFINITY;
  }
  const latitud = Number(destino.latitud);
  const longitud = Number(destino.longitud);
  if (!Number.isFinite(latitud) || !Number.isFinite(longitud)) {
    return Number.POSITIVE_INFINITY;
  }
  return haversineMetros(
    [ubicacion.latitud, ubicacion.longitud],
    [latitud, longitud],
  );
}

export function useSeguimientoUbicacion({
  activo,
  siguiendo,
  recorridoId,
  ruta,
  alPosicion,
  alPersistirUbicacion,
  alRecalcular,
  alLlegarDestino,
  alError,
}) {
  const callbacksRef = useRef({});
  callbacksRef.current = {
    alPosicion,
    alPersistirUbicacion,
    alRecalcular,
    alLlegarDestino,
    alError,
  };

  const rutaRef = useRef(ruta);
  rutaRef.current = ruta;

  const siguiendoRef = useRef(siguiendo);
  siguiendoRef.current = siguiendo;

  const posicionRef = useRef(null);
  const ultimaPersistenciaRef = useRef(0);
  const politicaRef = useRef(crearPoliticaRecalculo());
  const primeraPosicionRef = useRef(true);
  const ultimaLlegadaRef = useRef(null);

  useEffect(() => {
    if (!activo) {
      politicaRef.current.cancelar();
      return undefined;
    }

    if (!navigator.geolocation) {
      callbacksRef.current.alError?.(
        "Este navegador no soporta geolocalización.",
      );
      return undefined;
    }

    politicaRef.current.reiniciar();
    ultimaPersistenciaRef.current = 0;
    primeraPosicionRef.current = true;
    ultimaLlegadaRef.current = null;

    const watchId = navigator.geolocation.watchPosition(
      (posicion) => {
        const ubicacion = {
          latitud: posicion.coords.latitude,
          longitud: posicion.coords.longitude,
          precision_metros: posicion.coords.accuracy,
          recorrido_id: recorridoId,
        };
        posicionRef.current = ubicacion;
        callbacksRef.current.alPosicion?.(ubicacion);

        const ahora = Date.now();
        if (
          ahora - ultimaPersistenciaRef.current >=
          CONFIG_DINAMICA.intervaloPersistenciaUbicacionMs
        ) {
          ultimaPersistenciaRef.current = ahora;
          callbacksRef.current.alPersistirUbicacion?.(ubicacion);
        }

        const rutaActual = rutaRef.current;
        if (rutaActual?.estado !== "en_curso" || !siguiendoRef.current) {
          return;
        }

        const destino = rutaActual.siguiente_destino;
        if (destino) {
          const distancia = distanciaADestino(ubicacion, destino);
          const clave = `${recorridoId}:${destino.direccion_id}`;
          if (
            distancia <= CONFIG_DINAMICA.radioLlegadaMetros &&
            ultimaLlegadaRef.current !== clave
          ) {
            ultimaLlegadaRef.current = clave;
            primeraPosicionRef.current = false;
            const resultado = callbacksRef.current.alLlegarDestino?.(
              destino,
              ubicacion,
            );
            if (resultado && typeof resultado.then === "function") {
              resultado.then((ok) => {
                if (ok === false && ultimaLlegadaRef.current === clave) {
                  ultimaLlegadaRef.current = null;
                }
              });
            }
            return;
          }
        }

        if (primeraPosicionRef.current) {
          primeraPosicionRef.current = false;
          callbacksRef.current.alRecalcular?.(ubicacion);
          return;
        }

        if (rutaActual.geometria) {
          politicaRef.current.evaluar({
            punto: [ubicacion.latitud, ubicacion.longitud],
            coordenadas: rutaActual.geometria.coordinates,
            ahoraMs: ahora,
            alRecalcular: () => {
              callbacksRef.current.alRecalcular?.(posicionRef.current);
            },
          });
        }
      },
      (error) => {
        callbacksRef.current.alError?.(
          mensajeGeolocalizacion(error),
        );
      },
      {
        enableHighAccuracy: true,
        maximumAge: 2000,
        timeout: 10000,
      },
    );

    return () => {
      navigator.geolocation.clearWatch(watchId);
      politicaRef.current.cancelar();
    };
  }, [activo, recorridoId]);

  const cancelarRecalculo = useCallback(() => {
    politicaRef.current.cancelar();
  }, []);

  const registrarRecalculo = useCallback(() => {
    politicaRef.current.registrarRecalculo();
  }, []);

  return { cancelarRecalculo, registrarRecalculo };
}
