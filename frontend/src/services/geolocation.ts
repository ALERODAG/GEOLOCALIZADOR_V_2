import { useCallback, useEffect, useRef, useState } from "react";

export interface GeolocationState {
  readonly latitud: number;
  readonly longitud: number;
  readonly precision_metros: number;
  readonly siguiendo: boolean;
}

export function useGeolocation() {
  const [ubicacion, setUbicacion] = useState<{
    latitud: number;
    longitud: number;
    precision_metros: number;
  } | null>(null);
  const [siguiendo, setSiguiendo] = useState(false);
  const watchIdRef = useRef<number | null>(null);

  const iniciar = useCallback(() => {
    if ((navigator as any).geolocation) {
      (navigator as any).geolocation.getCurrentPosition(
        (pos: any) => {
          setUbicacion({
            latitud: pos.coords.latitude,
            longitud: pos.coords.longitude,
            precision_metros: pos.coords.accuracy,
          });
        },
        (error: any) => {
          console.error("Error de geolocalización:", error);
          setSiguiendo(false);
        },
        {
          enableHighAccuracy: true,
          maximumAge: 5000,
          timeout: 20000,
        }
      );

      watchIdRef.current = (navigator as any).geolocation.watchPosition(
        (pos: any) => {
          setUbicacion({
            latitud: pos.coords.latitude,
            longitud: pos.coords.longitude,
            precision_metros: pos.coords.accuracy,
          });
        },
        {
          enableHighAccuracy: true,
          maximumAge: 5000,
          timeout: 20000,
        }
      );
      setSiguiendo(true);
    } else {
      console.error("Geolocalización no soportada");
    }
  }, []);

  const detener = useCallback(() => {
    if (watchIdRef.current !== null) {
      (navigator as any).geolocation.clearWatch(watchIdRef.current);
      watchIdRef.current = null;
    }
    setSiguiendo(false);
  }, []);

  return { ubicacion, siguiendo, iniciar, detener };
}