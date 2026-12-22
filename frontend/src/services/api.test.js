import { beforeEach, describe, expect, it } from "vitest";

import api, { direccionesApi, normalizarError, recorridosApi } from "./api";

function respuesta(data, config, status = 200) {
  return {
    data,
    status,
    statusText: "OK",
    headers: {},
    config,
  };
}

describe("servicios de API", () => {
  beforeEach(() => {
    api.defaults.adapter = async (config) =>
      respuesta(
        {
          items: [
            {
              id: 1,
              nombre: "Casa",
              direccion_original: "Calle 1",
            },
          ],
          total: 1,
          page: 1,
          limit: 200,
        },
        config,
      );
  });

  it("envía filtros de listado y recupera datos", async () => {
    const { data } = await direccionesApi.listar({ q: "Casa", limit: 10 });
    expect(data.total).toBe(1);
    expect(data.items[0].nombre).toBe("Casa");
  });

  it("usa el método y la ruta correctos al optimizar", async () => {
    let peticion;
    api.defaults.adapter = async (config) => {
      peticion = config;
      return respuesta({ recorrido_id: 7, version: 2 }, config);
    };

    const { data } = await recorridosApi.optimizar(7, { version_esperada: 1 });
    expect(data.version).toBe(2);
    expect(peticion.method).toBe("post");
    expect(peticion.url).toBe("/recorridos/7/optimizar");
    expect(JSON.parse(peticion.data)).toEqual({ version_esperada: 1 });
  });

  it("normaliza errores del backend", async () => {
    const error = new Error("Request failed");
    error.response = {
      status: 502,
      data: {
        error: {
          codigo: "PROVEEDOR_RUTAS_NO_DISPONIBLE",
          mensaje: "El proveedor de rutas no está disponible.",
          detalles: null,
          request_id: "abc-123",
        },
      },
    };

    const normalizado = normalizarError(error);
    expect(normalizado.message).toContain("proveedor");
    expect(normalizado.codigo).toBe("PROVEEDOR_RUTAS_NO_DISPONIBLE");
    expect(normalizado.status).toBe(502);
    expect(normalizado.requestId).toBe("abc-123");
  });

  it("marca solicitudes canceladas", () => {
    const normalizado = normalizarError({ code: "ERR_CANCELED" });
    expect(normalizado.cancelada).toBe(true);
    expect(normalizado.codigo).toBe("SOLICITUD_CANCELADA");
  });

  it("propaga el error normalizado desde Axios", async () => {
    api.defaults.adapter = async () => {
      const error = new Error("falló");
      error.response = {
        status: 409,
        data: {
          error: {
            codigo: "VERSION_DESACTUALIZADA",
            mensaje: "La versión está desactualizada.",
          },
        },
      };
      throw error;
    };

    await expect(
      recorridosApi.recalcular(1, { version_esperada: 1 }),
    ).rejects.toMatchObject({
      codigo: "VERSION_DESACTUALIZADA",
      status: 409,
    });
  });
});
