import { describe, expect, it } from "vitest";

import {
  DISTANCIA_MINIMA_RUMBO_METROS,
  INCREMENTO_ZOOM,
  interpolarRumbo,
  normalizarRumbo,
  rumboEntrePuntos,
  rumboSegunMovimiento,
  zoomParaUbicacion,
} from "./mapa";

describe("zoomParaUbicacion", () => {
  it("aumenta el zoom un 30%", () => {
    expect(zoomParaUbicacion(13)).toBeCloseTo(13 * (1 + INCREMENTO_ZOOM));
  });

  it("no supera el zoom máximo del mapa", () => {
    expect(zoomParaUbicacion(18, 19)).toBe(19);
  });

  it("usa un zoom base si el valor no es válido", () => {
    expect(zoomParaUbicacion(undefined)).toBeCloseTo(13 * (1 + INCREMENTO_ZOOM));
  });
});

describe("rumboEntrePuntos", () => {
  it("calcula los cuatro puntos cardinales", () => {
    expect(rumboEntrePuntos([0, 0], [1, 0])).toBeCloseTo(0);
    expect(rumboEntrePuntos([0, 0], [0, 1])).toBeCloseTo(90);
    expect(rumboEntrePuntos([0, 0], [-1, 0])).toBeCloseTo(180);
    expect(rumboEntrePuntos([0, 0], [0, -1])).toBeCloseTo(270);
  });
});

describe("normalizarRumbo", () => {
  it("deja el rumbo dentro de 0 y 360", () => {
    expect(normalizarRumbo(-90)).toBeCloseTo(270);
    expect(normalizarRumbo(450)).toBeCloseTo(90);
    expect(normalizarRumbo(360)).toBeCloseTo(0);
    expect(normalizarRumbo(undefined)).toBe(0);
  });
});

describe("rumboSegunMovimiento", () => {
  it("devuelve null sin posición anterior", () => {
    expect(rumboSegunMovimiento(null, { latitud: 4.6, longitud: -74.1 })).toBeNull();
  });

  it("devuelve null si el desplazamiento es insignificante", () => {
    expect(
      rumboSegunMovimiento(
        { latitud: 4.6, longitud: -74.1 },
        { latitud: 4.6000001, longitud: -74.1 },
      ),
    ).toBeNull();
  });

  it("respeta la precisión reportada por el GPS", () => {
    const anterior = { latitud: 4.6, longitud: -74.1 };
    const actual = { latitud: 4.601, longitud: -74.1 };
    expect(rumboSegunMovimiento(anterior, actual, 200)).toBeNull();
    expect(rumboSegunMovimiento(anterior, actual, 5)).toBeCloseTo(0);
  });

  it("calcula el rumbo hacia el norte al avanzar en latitud", () => {
    expect(
      rumboSegunMovimiento(
        { latitud: 4.6, longitud: -74.1 },
        { latitud: 4.6 + DISTANCIA_MINIMA_RUMBO_METROS / 111194, longitud: -74.1 },
      ),
    ).toBeCloseTo(0);
  });
});

describe("interpolarRumbo", () => {
  it("avanza una fracción del camino más corto", () => {
    expect(interpolarRumbo(0, 90)).toBeCloseTo(45);
    expect(interpolarRumbo(0, 90, 1)).toBeCloseTo(90);
  });

  it("cruza el norte por el lado más corto", () => {
    expect(interpolarRumbo(350, 10)).toBeCloseTo(0);
    expect(interpolarRumbo(10, 350)).toBeCloseTo(0);
  });
});
