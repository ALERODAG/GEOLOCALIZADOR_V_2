import { describe, expect, it } from "vitest";

import {
  distanciaAPolilineaMetros,
  distanciaPuntoASegmentoMetros,
  formatearDistancia,
  formatearDuracion,
  geojsonAPosiciones,
  haversineMetros,
  ordenarPorVisita,
  recortarRutaRestante,
} from "./geo";

describe("haversineMetros", () => {
  it("devuelve cero para el mismo punto", () => {
    expect(haversineMetros([4.6, -74.1], [4.6, -74.1])).toBe(0);
  });

  it("calcula una distancia aproximada de un grado de latitud", () => {
    const distancia = haversineMetros([0, 0], [0, 1]);
    expect(distancia).toBeGreaterThan(111000);
    expect(distancia).toBeLessThan(112000);
  });
});

describe("distanciaAPolilineaMetros", () => {
  it("mide la distancia perpendicular a un segmento", () => {
    const distancia = distanciaPuntoASegmentoMetros(
      [0.001, 0.005],
      [0, 0],
      [0, 0.01],
    );
    expect(distancia).toBeGreaterThan(90);
    expect(distancia).toBeLessThan(130);
  });

  it("usa el segmento más cercano de una polilínea", () => {
    const coordenadas = [
      [0, 0],
      [0, 0.01],
      [0.01, 0.01],
    ];
    const distancia = distanciaAPolilineaMetros([0.011, 0.01], coordenadas);
    expect(distancia).toBeGreaterThan(90);
    expect(distancia).toBeLessThan(130);
  });

  it("devuelve infinito sin coordenadas", () => {
    expect(distanciaAPolilineaMetros([0, 0], [])).toBe(Number.POSITIVE_INFINITY);
  });
});

describe("recortarRutaRestante", () => {
  const ruta = [
    [0, 0],
    [0, 0.01],
    [0.01, 0.01],
  ];

  it("descarta el tramo ya recorrido desde el punto más cercano", () => {
    expect(recortarRutaRestante(ruta, [0, 0.005])).toEqual([
      [0, 0.005],
      [0, 0.01],
      [0.01, 0.01],
    ]);
  });

  it("conserva la ruta completa si el punto está al inicio", () => {
    expect(recortarRutaRestante(ruta, [0, 0])).toEqual(ruta);
  });

  it("devuelve el último punto al llegar al final", () => {
    expect(recortarRutaRestante(ruta, [0.01, 0.01])).toEqual([
      [0.01, 0.01],
    ]);
  });

  it("maneja entradas vacías o sin punto", () => {
    expect(recortarRutaRestante([], [0, 0])).toEqual([]);
    expect(recortarRutaRestante(ruta, null)).toEqual(ruta);
  });
});

describe("geojsonAPosiciones", () => {
  it("convierte LineString de longitud-latitud a latitud-longitud", () => {
    expect(
      geojsonAPosiciones({
        type: "LineString",
        coordinates: [
          [-74.1, 4.6],
          [-74.2, 4.7],
        ],
      }),
    ).toEqual([
      [4.6, -74.1],
      [4.7, -74.2],
    ]);
  });

  it("soporta MultiLineString y geometrías inválidas", () => {
    expect(
      geojsonAPosiciones({
        type: "MultiLineString",
        coordinates: [
          [
            [-74.1, 4.6],
            [-74.2, 4.7],
          ],
          [
            [-74.3, 4.8],
            [-74.4, 4.9],
          ],
        ],
      }),
    ).toHaveLength(4);
    expect(geojsonAPosiciones(null)).toEqual([]);
  });
});

describe("formato", () => {
  it("formatea distancias y duraciones", () => {
    expect(formatearDistancia(850)).toBe("850 m");
    expect(formatearDistancia(1520)).toBe("1,5 km");
    expect(formatearDistancia(15200)).toBe("15 km");
    expect(formatearDuracion(45)).toBe("45 s");
    expect(formatearDuracion(600)).toBe("10 min");
    expect(formatearDuracion(5400)).toBe("1 h 30 min");
    expect(formatearDuracion(3600)).toBe("1 h");
  });
});

describe("ordenarPorVisita", () => {
  it("ordena los destinos según la optimización de la ruta", () => {
    const destinos = [
      { direccion_id: 9, orden_visita: 3 },
      { direccion_id: 7, orden_visita: 1 },
      { direccion_id: 8, orden_visita: 2 },
    ];

    expect(ordenarPorVisita(destinos).map((destino) => destino.direccion_id)).toEqual([
      7, 8, 9,
    ]);
    expect(destinos.map((destino) => destino.direccion_id)).toEqual([9, 7, 8]);
  });

  it("tolera destinos sin orden y listas vacías", () => {
    expect(ordenarPorVisita([])).toEqual([]);
    expect(ordenarPorVisita(null)).toEqual([]);
    const resultado = ordenarPorVisita([
      { direccion_id: 1 },
      { direccion_id: 2, orden_visita: 2 },
      { direccion_id: 3, orden_visita: 1 },
    ]);
    expect(resultado.map((destino) => destino.direccion_id)).toEqual([3, 2, 1]);
  });
});
