import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { DestinosPanel } from "./DestinosPanel";
import { AppProvider, useApp } from "../context/AppContext";
import api from "../services/api";

function respuesta(data, config) {
  return {
    data,
    status: 200,
    statusText: "OK",
    headers: {},
    config,
  };
}

const DESTINO = {
  direccion_id: 2,
  nombre: "caobo",
  direccion_original: "Conjunto Caobo",
  latitud: 4.6105,
  longitud: -74.1105,
  orden_visita: 1,
  estado_visita: "pendiente",
  es_siguiente: true,
};

function Harness() {
  const { abrirRecorrido } = useApp();
  return (
    <>
      <button type="button" onClick={() => abrirRecorrido(10)}>
        abrir
      </button>
      <DestinosPanel />
    </>
  );
}

function configurarApi({ conRuta = false } = {}) {
  const estado = {
    direcciones: [
      {
        id: 1,
        nombre: "hortensia",
        direccion_original: "Conjunto Hortensia",
        ciudad: "Soacha",
        departamento: "Cundinamarca",
        latitud: 4.62,
        longitud: -74.12,
      },
      {
        id: 2,
        nombre: "caobo",
        direccion_original: "Conjunto Caobo",
        ciudad: "Soacha",
        departamento: "Cundinamarca",
        latitud: 4.6105,
        longitud: -74.1105,
      },
    ],
    recorrido: conRuta
      ? {
          id: 10,
          nombre: "Ruta",
          estado: "en_curso",
          modalidad: "distancia",
          volver_origen: false,
          latitud_origen: 4.61,
          longitud_origen: -74.11,
          distancia_total: 1700,
          tiempo_estimado: 300,
          version: 2,
          fecha_creacion: new Date().toISOString(),
          fecha_actualizacion: new Date().toISOString(),
          fecha_finalizacion: null,
          destinos: [DESTINO],
          ultima_latitud: null,
          ultima_longitud: null,
          ultima_ubicacion_en: null,
        }
      : null,
    ruta: conRuta
      ? {
          recorrido_id: 10,
          version: 2,
          estado: "en_curso",
          modalidad: "distancia",
          volver_origen: false,
          latitud_origen: 4.61,
          longitud_origen: -74.11,
          distancia_total: 1700,
          tiempo_estimado: 300,
          geometria: null,
          tramos: [],
          destinos: [DESTINO],
          siguiente_destino: DESTINO,
          proveedor_ruta: "fake",
          ruta_estimada: false,
          advertencias: [],
          stale: false,
          actualizado_en: new Date().toISOString(),
        }
      : null,
    rutasEliminadas: [],
    direccionesEliminadas: [],
  };

  api.defaults.adapter = async (config) => {
    const url = config.url || "";
    const metodo = (config.method || "get").toLowerCase();

    if (url === "/direcciones" && metodo === "get") {
      return respuesta(
        { items: estado.direcciones, total: estado.direcciones.length },
        config,
      );
    }
    if (url === "/direcciones" && metodo === "post") {
      const payload = JSON.parse(config.data || "{}");
      const nueva = {
        id: 3,
        ...payload,
        latitud: 4.61,
        longitud: -74.11,
      };
      estado.direcciones = [...estado.direcciones, nueva];
      return respuesta(nueva, config);
    }
    if (url === "/conjuntos" && metodo === "get") {
      const q = String(config.params?.q || "").toLowerCase();
      const items = q.includes("caobo")
        ? [
            {
              id: 99,
              nombre: "Caobo",
              etapa: 1,
              etapa_nombre: "Centro",
              latitud: 4.61,
              longitud: -74.11,
            },
          ]
        : [];
      return respuesta(
        { items, total: items.length, limit: 8, etapa: null },
        config,
      );
    }
    if (url === "/direcciones" && metodo === "delete") {
      estado.direccionesEliminadas.push(url);
      estado.direcciones = [];
      return respuesta({}, config);
    }
    if (url === "/direcciones/2" && metodo === "delete") {
      estado.direccionesEliminadas.push(url);
      estado.direcciones = estado.direcciones.filter(
        (direccion) => direccion.id !== 2,
      );
      return respuesta({}, config);
    }
    if (url === "/recorridos" && metodo === "get") {
      return respuesta(
        {
          items: estado.recorrido ? [estado.recorrido] : [],
          total: estado.recorrido ? 1 : 0,
        },
        config,
      );
    }
    if (url === "/recorridos/10" && metodo === "get") {
      return respuesta(estado.recorrido, config);
    }
    if (url === "/recorridos/10/ruta" && metodo === "get") {
      return respuesta(estado.ruta, config);
    }
    if (url === "/recorridos/10/destinos/2" && metodo === "delete") {
      estado.rutasEliminadas.push(url);
      estado.ruta = { ...estado.ruta, version: 3, destinos: [] };
      return respuesta(estado.ruta, config);
    }
    if (url === "/ubicacion/actual") {
      return respuesta({ latitud: 4.61, longitud: -74.11 }, config);
    }
    if (url === "/ubicacion/actualizar" && metodo === "post") {
      return respuesta(JSON.parse(config.data || "{}"), config);
    }
    return respuesta({}, config);
  };

  return estado;
}

describe("DestinosPanel", () => {
  beforeEach(() => {
    configurarApi();
  });

  it("ordena los destinos por distancia desde la ubicación actual", async () => {
    const { container } = render(
      <AppProvider>
        <DestinosPanel />
      </AppProvider>,
    );

    await screen.findByText("hortensia");
    const nombres = Array.from(
      container.querySelectorAll(".destino-fila .destino-info strong"),
    ).map((nodo) => nodo.textContent);

    expect(nombres).toEqual(["caobo", "hortensia"]);
  });

  it("el check pone el círculo en verde", async () => {
    const { container } = render(
      <AppProvider>
        <DestinosPanel />
      </AppProvider>,
    );

    await screen.findByText("hortensia");
    fireEvent.click(screen.getByRole("button", { name: "Seleccionar caobo" }));

    await waitFor(() => {
      const fila = container.querySelector(".destino-fila.seleccionado");
      expect(fila).toHaveTextContent("caobo");
      expect(fila.querySelector(".destino-orden svg")).not.toBeNull();
    });
  });

  it("la X quita del recorrido, recalcula y elimina de la lista", async () => {
    const estado = configurarApi({ conRuta: true });
    const confirmar = vi.spyOn(window, "confirm").mockReturnValue(false);

    render(
      <AppProvider>
        <Harness />
      </AppProvider>,
    );

    fireEvent.click(screen.getByRole("button", { name: "abrir" }));
    await screen.findByRole("button", { name: "Quitar caobo" });
    fireEvent.click(screen.getByRole("button", { name: "Quitar caobo" }));

    await waitFor(() =>
      expect(screen.queryByText("caobo")).not.toBeInTheDocument(),
    );
    expect(estado.rutasEliminadas).toContain("/recorridos/10/destinos/2");
    expect(estado.direccionesEliminadas).toContain("/direcciones/2");
    expect(confirmar).not.toHaveBeenCalled();
    confirmar.mockRestore();
  });

  it("la voz llena el cuadro y muestra coincidencias al soltar", async () => {
    class ReconocimientoFalso {
      constructor() {
        this.start = vi.fn();
        this.stop = vi.fn();
        this.abort = vi.fn();
        ReconocimientoFalso.instancias.push(this);
      }
    }
    ReconocimientoFalso.instancias = [];
    const descriptorOriginal = Object.getOwnPropertyDescriptor(
      window,
      "SpeechRecognition",
    );
    Object.defineProperty(window, "SpeechRecognition", {
      configurable: true,
      value: ReconocimientoFalso,
    });

    const { container } = render(
      <AppProvider>
        <DestinosPanel />
      </AppProvider>,
    );

    await screen.findByText("hortensia");
    const cantidadInicial = container.querySelectorAll(".destino-fila").length;
    const boton = screen.getByRole("button", {
      name: "Mantén presionado para buscar por voz",
    });
    fireEvent.mouseDown(boton);
    const reconocimiento = ReconocimientoFalso.instancias[0];

    await act(async () => {
      reconocimiento.onresult({
        resultIndex: 0,
        results: [{ 0: { transcript: "Cao" }, isFinal: false }],
      });
    });

    expect(screen.getByLabelText("Nombre del conjunto o dirección")).toHaveValue(
      "Cao",
    );

    await act(async () => {
      reconocimiento.onresult({
        resultIndex: 0,
        results: [{ 0: { transcript: "Caobo" }, isFinal: true }],
      });
    });

    expect(screen.getByLabelText("Nombre del conjunto o dirección")).toHaveValue(
      "Caobo",
    );

    await act(async () => {
      fireEvent.mouseUp(boton);
      reconocimiento.onend();
    });

    expect(
      await screen.findByRole("option", { name: /Caobo/ }),
    ).toBeInTheDocument();
    expect(container.querySelectorAll(".destino-fila")).toHaveLength(
      cantidadInicial,
    );

    if (descriptorOriginal) {
      Object.defineProperty(window, "SpeechRecognition", descriptorOriginal);
    } else {
      delete window.SpeechRecognition;
    }
  });

  it("limpia todas las direcciones de una vez", async () => {
    const estado = configurarApi();

    render(
      <AppProvider>
        <DestinosPanel />
      </AppProvider>,
    );

    await screen.findByText("hortensia");
    fireEvent.click(screen.getByRole("button", { name: /Limpiar todas/ }));

    await waitFor(() =>
      expect(screen.queryByText("hortensia")).not.toBeInTheDocument(),
    );
    expect(screen.queryByText("caobo")).not.toBeInTheDocument();
    expect(estado.direccionesEliminadas).toContain("/direcciones");
  });
});
