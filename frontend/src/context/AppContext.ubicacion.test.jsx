import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import api from "../services/api";
import { AppProvider, useApp } from "./AppContext";

const DESTINO_1 = {
  direccion_id: 1,
  nombre: "Uno",
  direccion_original: "Calle 1",
  latitud: 4.65,
  longitud: -74.05,
  orden_visita: 1,
  estado_visita: "pendiente",
  es_siguiente: true,
};
const DESTINO_2 = {
  direccion_id: 2,
  nombre: "Dos",
  direccion_original: "Calle 2",
  latitud: 4.7,
  longitud: -74.02,
  orden_visita: 2,
  estado_visita: "pendiente",
  es_siguiente: false,
};

function respuesta(data, config) {
  return {
    data,
    status: 200,
    statusText: "OK",
    headers: {},
    config,
  };
}

function Sonda() {
  const { abrirRecorrido, marcarVisitado, ubicacionActual, ruta } = useApp();
  return (
    <>
      <button type="button" onClick={() => abrirRecorrido(10)}>
        abrir
      </button>
      <button type="button" onClick={() => marcarVisitado(1)}>
        marcar
      </button>
      <span data-testid="ubicacion">
        {ubicacionActual
          ? `${ubicacionActual.latitud},${ubicacionActual.longitud}`
          : "sin"}
      </span>
      <span data-testid="ruta">{ruta ? `v${ruta.version}` : "sin-ruta"}</span>
    </>
  );
}

describe("AppContext.ubicacion actual", () => {
  it("actualiza la ubicacion actual al destino marcado como visitado", async () => {
    const estado = {
      marcarPayload: null,
      ubicacionPayload: null,
    };
    const rutaBase = {
      recorrido_id: 10,
      version: 3,
      estado: "en_curso",
      modalidad: "distancia",
      volver_origen: false,
      latitud_origen: 4.6,
      longitud_origen: -74.1,
      distancia_total: 1500,
      tiempo_estimado: 400,
      geometria: {
        type: "LineString",
        coordinates: [
          [-74.1, 4.6],
          [-74.05, 4.65],
          [-74.02, 4.7],
        ],
      },
      tramos: [],
      destinos: [DESTINO_1, DESTINO_2],
      siguiente_destino: DESTINO_1,
      proveedor_ruta: "fake",
      ruta_estimada: false,
      advertencias: [],
      stale: false,
      actualizado_en: new Date().toISOString(),
    };
    const recorrido = {
      id: 10,
      nombre: "Ruta",
      estado: "en_curso",
      modalidad: "distancia",
      volver_origen: false,
      latitud_origen: 4.6,
      longitud_origen: -74.1,
      distancia_total: 1500,
      tiempo_estimado: 400,
      version: 3,
      fecha_creacion: new Date().toISOString(),
      fecha_actualizacion: new Date().toISOString(),
      fecha_finalizacion: null,
      destinos: [DESTINO_1, DESTINO_2],
      ultima_latitud: 4.6,
      ultima_longitud: -74.1,
      ultima_ubicacion_en: new Date().toISOString(),
    };

    api.defaults.adapter = async (config) => {
      const url = config.url || "";
      const metodo = (config.method || "get").toLowerCase();
      if (url === "/direcciones" && metodo === "get") {
        return respuesta({ items: [], total: 0, page: 1, limit: 200 }, config);
      }
      if (url === "/recorridos" && metodo === "get") {
        return respuesta({ items: [recorrido], total: 1 }, config);
      }
      if (url === "/ubicacion/actual" && metodo === "get") {
        return respuesta(
          {
            latitud: 4.6,
            longitud: -74.1,
            precision_metros: 15,
            recorrido_id: null,
            actualizada_en: new Date().toISOString(),
          },
          config,
        );
      }
      if (url === "/recorridos/10/ruta" && metodo === "get") {
        return respuesta(rutaBase, config);
      }
      if (url === "/recorridos/10" && metodo === "get") {
        return respuesta(recorrido, config);
      }
      if (url === "/recorridos/10/marcar-visitado" && metodo === "post") {
        estado.marcarPayload = JSON.parse(config.data || "{}");
        return respuesta(
          {
            ...rutaBase,
            version: 4,
            destinos: [
              { ...DESTINO_1, estado_visita: "visitado", es_siguiente: false },
              { ...DESTINO_2, es_siguiente: true },
            ],
            siguiente_destino: { ...DESTINO_2, es_siguiente: true },
          },
          config,
        );
      }
      if (url === "/ubicacion/actualizar" && metodo === "post") {
        estado.ubicacionPayload = JSON.parse(config.data || "{}");
        return respuesta(
          {
            ...estado.ubicacionPayload,
            actualizada_en: new Date().toISOString(),
          },
          config,
        );
      }
      return respuesta({}, config);
    };

    render(
      <AppProvider>
        <Sonda />
      </AppProvider>,
    );

    await waitFor(() =>
      expect(screen.getByTestId("ubicacion")).toHaveTextContent("4.6,-74.1"),
    );
    fireEvent.click(screen.getByRole("button", { name: "abrir" }));
    await waitFor(() =>
      expect(screen.getByTestId("ruta")).toHaveTextContent("v3"),
    );

    fireEvent.click(screen.getByRole("button", { name: "marcar" }));

    await waitFor(() =>
      expect(screen.getByTestId("ruta")).toHaveTextContent("v4"),
    );
    expect(estado.marcarPayload.ubicacion).toMatchObject({
      latitud: 4.65,
      longitud: -74.05,
      recorrido_id: 10,
    });
    expect(estado.ubicacionPayload).toMatchObject({
      latitud: 4.65,
      longitud: -74.05,
      recorrido_id: 10,
    });
    expect(screen.getByTestId("ubicacion")).toHaveTextContent("4.65,-74.05");
  });

  it("sigue la ubicación en vivo aunque no haya recorrido activo", async () => {
    const descriptorOriginal = Object.getOwnPropertyDescriptor(
      navigator,
      "geolocation",
    );
    let alRecibir = null;
    const ubicacionesEnviadas = [];

    Object.defineProperty(navigator, "geolocation", {
      configurable: true,
      value: {
        getCurrentPosition: (exito) =>
          exito({
            coords: { latitude: 4.6, longitude: -74.1, accuracy: 10 },
          }),
        watchPosition: (exito) => {
          alRecibir = exito;
          return 99;
        },
        clearWatch: vi.fn(),
      },
    });

    api.defaults.adapter = async (config) => {
      const url = config.url || "";
      const metodo = (config.method || "get").toLowerCase();
      if (url === "/direcciones" && metodo === "get") {
        return respuesta({ items: [], total: 0 }, config);
      }
      if (url === "/recorridos" && metodo === "get") {
        return respuesta({ items: [], total: 0 }, config);
      }
      if (url === "/ubicacion/actualizar" && metodo === "post") {
        const datos = JSON.parse(config.data || "{}");
        ubicacionesEnviadas.push(datos);
        return respuesta({ ...datos, actualizada_en: new Date().toISOString() }, config);
      }
      return respuesta({}, config);
    };

    const { unmount } = render(
      <AppProvider>
        <Sonda />
      </AppProvider>,
    );

    await waitFor(() =>
      expect(screen.getByTestId("ubicacion")).toHaveTextContent("4.6,-74.1"),
    );

    await act(async () => {
      alRecibir({
        coords: { latitude: 4.62, longitude: -74.12, accuracy: 8 },
      });
    });

    expect(screen.getByTestId("ubicacion")).toHaveTextContent("4.62,-74.12");
    await waitFor(() => expect(ubicacionesEnviadas.length).toBeGreaterThan(0));

    unmount();
    if (descriptorOriginal) {
      Object.defineProperty(navigator, "geolocation", descriptorOriginal);
    } else {
      delete navigator.geolocation;
    }
  });
});
