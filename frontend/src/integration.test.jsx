import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";

import { AddressPanel } from "./components/AddressPanel";
import { RoutePlanner } from "./components/RoutePlanner";
import { AppProvider } from "./context/AppContext";
import api from "./services/api";

function respuesta(data, config) {
  return {
    data,
    status: 200,
    statusText: "OK",
    headers: {},
    config,
  };
}

function configurarApi(direcciones = [], conjuntos = []) {
  const estado = {
    direcciones: [...direcciones],
    recorridos: [],
    conjuntos: [...conjuntos],
    ultimoPayload: null,
  };

  api.defaults.adapter = async (config) => {
    const url = config.url || "";
    const metodo = (config.method || "get").toLowerCase();

    if (url === "/direcciones" && metodo === "get") {
      return respuesta(
        {
          items: estado.direcciones,
          total: estado.direcciones.length,
          page: 1,
          limit: 200,
        },
        config,
      );
    }

    if (url === "/conjuntos" && metodo === "get") {
      const termino = String(config.params?.q || "").toLowerCase();
      const items = estado.conjuntos.filter((conjunto) =>
        conjunto.nombre.toLowerCase().includes(termino),
      );
      return respuesta(
        { items, total: items.length, limit: config.params?.limit ?? 20 },
        config,
      );
    }

    if (url === "/direcciones" && metodo === "post") {
      const datos = JSON.parse(config.data || "{}");
      estado.ultimoPayload = datos;
      const nueva = {
        ...DIRECCION,
        id: estado.direcciones.length + 1,
        nombre: datos.nombre,
        direccion_original: datos.direccion_original,
        ciudad: datos.ciudad ?? DIRECCION.ciudad,
        latitud: datos.latitud ?? DIRECCION.latitud,
        longitud: datos.longitud ?? DIRECCION.longitud,
      };
      estado.direcciones = [nueva, ...estado.direcciones];
      return respuesta(nueva, config);
    }

    if (url === "/recorridos" && metodo === "get") {
      return respuesta({ items: estado.recorridos, total: estado.recorridos.length }, config);
    }

    if (url === "/recorridos" && metodo === "post") {
      const datos = JSON.parse(config.data || "{}");
      const destinos = (datos.direccion_ids || []).map((id, indice) => ({
        direccion_id: id,
        nombre: `Destino ${indice + 1}`,
        direccion_original: "Dirección de prueba",
        latitud: 4.61,
        longitud: -74.11,
        orden_visita: indice + 1,
        estado_visita: "pendiente",
        fecha_visita: null,
      }));
      const recorrido = {
        id: 10,
        nombre: datos.nombre,
        estado: "borrador",
        modalidad: datos.modalidad,
        volver_origen: datos.volver_origen,
        latitud_origen: datos.latitud_origen,
        longitud_origen: datos.longitud_origen,
        distancia_total: 0,
        tiempo_estimado: 0,
        version: 1,
        fecha_creacion: new Date().toISOString(),
        fecha_actualizacion: new Date().toISOString(),
        fecha_finalizacion: null,
        destinos,
        ultima_latitud: null,
        ultima_longitud: null,
        ultima_ubicacion_en: null,
      };
      estado.recorridos = [recorrido];
      return respuesta(recorrido, config);
    }

    if (url.endsWith("/optimizar")) {
      const recorrido = estado.recorridos[0];
      const ruta = {
        recorrido_id: recorrido.id,
        version: 2,
        estado: "planificado",
        modalidad: recorrido.modalidad,
        volver_origen: false,
        latitud_origen: recorrido.latitud_origen,
        longitud_origen: recorrido.longitud_origen,
        distancia_total: 1200,
        tiempo_estimado: 300,
        geometria: {
          type: "LineString",
          coordinates: [
            [-74.11, 4.61],
            [-74.12, 4.62],
          ],
        },
        tramos: [],
        destinos: recorrido.destinos.map((destino, indice) => ({
          ...destino,
          es_siguiente: indice === 0,
        })),
        siguiente_destino: {
          ...recorrido.destinos[0],
          es_siguiente: true,
        },
        proveedor_ruta: "fake",
        ruta_estimada: false,
        advertencias: [],
        stale: false,
        actualizado_en: new Date().toISOString(),
      };
      return respuesta(ruta, config);
    }

    if (url === "/ubicacion/actual") {
      const error = new Error("sin ubicación");
      error.response = {
        status: 404,
        data: {
          error: {
            codigo: "UBICACION_NO_DISPONIBLE",
            mensaje: "Todavía no se ha registrado una ubicación.",
          },
        },
      };
      throw error;
    }

    return respuesta({}, config);
  };

  return estado;
}

const DIRECCION = {
  id: 1,
  nombre: "Casa",
  direccion_original: "Calle 10 # 20-30",
  direccion_normalizada: "Calle 10 # 20-30, Bogotá",
  ciudad: "Bogotá",
  departamento: "Cundinamarca",
  pais: "Colombia",
  latitud: 4.61,
  longitud: -74.11,
  proveedor_geocodificacion: "fake",
  activo: true,
};

describe("integración de la interfaz", () => {
  beforeEach(() => {
    configurarApi([]);
  });

  it("carga y selecciona una dirección", async () => {
    configurarApi([DIRECCION]);
    render(
      <AppProvider>
        <AddressPanel />
      </AppProvider>,
    );

    expect(await screen.findByText("Casa")).toBeInTheDocument();
    const checkbox = screen.getByRole("checkbox");
    fireEvent.click(checkbox);

    expect(document.querySelector(".seleccion-numero")).toHaveTextContent("1");
    expect(screen.getByText(/destino seleccionado/)).toBeInTheDocument();
  });

  it("agrega una dirección desde el campo rápido", async () => {
    const estado = configurarApi([]);
    render(
      <AppProvider>
        <AddressPanel />
      </AppProvider>,
    );

    const input = screen.getByLabelText("Dirección a agregar");
    fireEvent.change(input, { target: { value: "Calle 10 # 20-30" } });
    fireEvent.click(screen.getByRole("button", { name: "Agregar" }));

    await waitFor(() => expect(estado.direcciones).toHaveLength(1));
    expect(estado.direcciones[0].direccion_original).toBe("Calle 10 # 20-30");
    await waitFor(() => expect(input).toHaveValue(""));
  });

  it("envía el conjunto con las coordenadas ancladas del catálogo o mapa", async () => {
    const estado = configurarApi(
      [],
      [
        {
          id: 7,
          nombre: "Agapanto I",
          nombre_normalizado: "agapanto i",
          etapa: 1,
          etapa_nombre: "Oriental",
          referencia: null,
          latitud: 4.59,
          longitud: -74.22,
          activo: true,
        },
      ],
    );
    render(
      <AppProvider>
        <AddressPanel />
      </AppProvider>,
    );

    const input = screen.getByLabelText("Dirección a agregar");
    fireEvent.change(input, { target: { value: "Aga" } });

    const opcion = await screen.findByRole("option", { name: /Agapanto I/ });
    fireEvent.click(opcion);

    expect(input).toHaveValue(
      "Conjunto Agapanto I, Ciudad Verde, Soacha, Cundinamarca",
    );

    fireEvent.click(screen.getByRole("button", { name: "Agregar" }));

    await waitFor(() => expect(estado.ultimoPayload).not.toBeNull());
    expect(estado.ultimoPayload.nombre).toBe("Conjunto Agapanto I");
    expect(estado.ultimoPayload.ciudad).toBe("Soacha");
    expect(estado.ultimoPayload.departamento).toBe("Cundinamarca");
    expect(estado.ultimoPayload.latitud).toBe(4.59);
    expect(estado.ultimoPayload.longitud).toBe(-74.22);
  });

  it("permite agregar un lugar sugerido por la IA sin prefijo de conjunto", async () => {
    const estado = configurarApi(
      [],
      [
        {
          id: 9,
          nombre: "Centro Comercial Gran Plaza Mercurio",
          nombre_normalizado: "centro comercial gran plaza mercurio",
          etapa: 0,
          etapa_nombre: null,
          referencia: "Cra. 7 #32-35, Soacha, Cundinamarca",
          latitud: 4.5785,
          longitud: -74.2174,
          activo: true,
          origen: "gemini",
          confianza: 0.95,
        },
      ],
    );
    render(
      <AppProvider>
        <AddressPanel />
      </AppProvider>,
    );

    const input = screen.getByLabelText("Dirección a agregar");
    fireEvent.change(input, { target: { value: "mercurio" } });

    const opcion = await screen.findByRole("option", { name: /Mercurio/ });
    fireEvent.click(opcion);

    expect(input).toHaveValue("Cra. 7 #32-35, Soacha, Cundinamarca");

    fireEvent.click(screen.getByRole("button", { name: "Agregar" }));

    await waitFor(() => expect(estado.ultimoPayload).not.toBeNull());
    expect(estado.ultimoPayload.nombre).toBe(
      "Centro Comercial Gran Plaza Mercurio",
    );
    expect(estado.ultimoPayload.ciudad).toBeUndefined();
    expect(estado.ultimoPayload.latitud).toBe(4.5785);
    expect(estado.ultimoPayload.longitud).toBe(-74.2174);
  });

  it("usa el conjunto sugerido aunque no se haga clic en la opción", async () => {
    const estado = configurarApi(
      [],
      [
        {
          id: 8,
          nombre: "Caobo",
          nombre_normalizado: "caobo",
          etapa: 10,
          etapa_nombre: "Rotonda",
          referencia: null,
          latitud: null,
          longitud: null,
          activo: true,
        },
      ],
    );
    render(
      <AppProvider>
        <AddressPanel />
      </AppProvider>,
    );

    const input = screen.getByLabelText("Dirección a agregar");
    fireEvent.change(input, { target: { value: "caobo" } });

    await screen.findByRole("option", { name: /Caobo/ });
    fireEvent.click(screen.getByRole("button", { name: "Agregar" }));

    await waitFor(() => expect(estado.ultimoPayload).not.toBeNull());
    expect(estado.ultimoPayload.nombre).toBe("Conjunto Caobo");
    expect(estado.ultimoPayload.direccion_original).toBe(
      "Conjunto Caobo, Ciudad Verde, Soacha, Cundinamarca",
    );
    expect(estado.ultimoPayload.ciudad).toBe("Soacha");
    expect(estado.ultimoPayload.latitud).toBeUndefined();
  });

  it("muestra el planificador sin recorridos guardados", async () => {
    render(
      <AppProvider>
        <RoutePlanner />
      </AppProvider>,
    );

    expect(
      await screen.findByRole("heading", { name: "Nuevo recorrido" }),
    ).toBeInTheDocument();
    expect(
      await screen.findByText("Todavía no tienes recorridos guardados."),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /Crear y optimizar ruta/ }),
    ).toBeDisabled();
  });
});
