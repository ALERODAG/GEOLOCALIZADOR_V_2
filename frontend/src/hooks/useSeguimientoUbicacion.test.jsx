import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { useSeguimientoUbicacion } from "./useSeguimientoUbicacion";

const RUTA = {
  estado: "en_curso",
  siguiente_destino: {
    direccion_id: 1,
    nombre: "Destino uno",
    latitud: 4.65,
    longitud: -74.05,
  },
  geometria: {
    type: "LineString",
    coordinates: [
      [-74.1, 4.6],
      [-74.05, 4.65],
    ],
  },
};

function instalarGeolocalizacion() {
  let alRecibir = null;
  let alFallar = null;
  const clearWatch = vi.fn();
  const watchPosition = vi.fn((exito, error) => {
    alRecibir = exito;
    alFallar = error;
    return 7;
  });
  Object.defineProperty(navigator, "geolocation", {
    configurable: true,
    value: { watchPosition, clearWatch },
  });
  return {
    watchPosition,
    clearWatch,
    emitir: (latitud, longitud, accuracy = 10) =>
      act(async () => {
        alRecibir({
          coords: { latitude: latitud, longitude: longitud, accuracy },
        });
        await Promise.resolve();
      }),
    fallar: (error) => act(() => alFallar(error)),
  };
}

describe("useSeguimientoUbicacion", () => {
  const descriptorOriginal = Object.getOwnPropertyDescriptor(
    navigator,
    "geolocation",
  );

  afterEach(() => {
    if (descriptorOriginal) {
      Object.defineProperty(navigator, "geolocation", descriptorOriginal);
    } else {
      delete navigator.geolocation;
    }
  });

  it("usa la primera posición en vivo para recalcular la ruta", async () => {
    const geo = instalarGeolocalizacion();
    const alPosicion = vi.fn();
    const alRecalcular = vi.fn();
    const alLlegarDestino = vi.fn();
    const alPersistirUbicacion = vi.fn();

    const { unmount } = renderHook(() =>
      useSeguimientoUbicacion({
        activo: true,
        siguiendo: true,
        recorridoId: 10,
        ruta: RUTA,
        alPosicion,
        alPersistirUbicacion,
        alRecalcular,
        alLlegarDestino,
        alError: vi.fn(),
      }),
    );

    await geo.emitir(4.6, -74.1, 8);

    expect(alPosicion).toHaveBeenCalledWith({
      latitud: 4.6,
      longitud: -74.1,
      precision_metros: 8,
      recorrido_id: 10,
    });
    expect(alRecalcular).toHaveBeenCalledTimes(1);
    expect(alRecalcular).toHaveBeenCalledWith({
      latitud: 4.6,
      longitud: -74.1,
      precision_metros: 8,
      recorrido_id: 10,
    });
    expect(alPersistirUbicacion).toHaveBeenCalled();
    expect(alLlegarDestino).not.toHaveBeenCalled();

    unmount();
    expect(geo.clearWatch).toHaveBeenCalledWith(7);
  });

  it("avisa una sola vez al llegar al siguiente destino", async () => {
    const geo = instalarGeolocalizacion();
    const alRecalcular = vi.fn();
    const alLlegarDestino = vi.fn().mockResolvedValue(true);

    const { unmount } = renderHook(() =>
      useSeguimientoUbicacion({
        activo: true,
        siguiendo: true,
        recorridoId: 10,
        ruta: RUTA,
        alPosicion: vi.fn(),
        alPersistirUbicacion: vi.fn(),
        alRecalcular,
        alLlegarDestino,
        alError: vi.fn(),
      }),
    );

    await geo.emitir(4.6, -74.1);
    expect(alRecalcular).toHaveBeenCalledTimes(1);

    await geo.emitir(4.6502, -74.0502);
    expect(alLlegarDestino).toHaveBeenCalledTimes(1);
    expect(alLlegarDestino).toHaveBeenCalledWith(
      RUTA.siguiente_destino,
      expect.objectContaining({
        latitud: 4.6502,
        longitud: -74.0502,
        recorrido_id: 10,
      }),
    );

    await geo.emitir(4.6503, -74.0503);
    expect(alLlegarDestino).toHaveBeenCalledTimes(1);

    unmount();
  });
});
