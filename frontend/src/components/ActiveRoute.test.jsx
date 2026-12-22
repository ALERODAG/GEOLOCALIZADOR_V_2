import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  useApp: vi.fn(),
}));

vi.mock("../context/AppContext", () => ({
  useApp: mocks.useApp,
}));

import { ActiveRoute } from "./ActiveRoute";

function destino(id, nombre, orden, { visitado = false, siguiente = false } = {}) {
  return {
    direccion_id: id,
    nombre,
    direccion_original: `Dirección ${id}`,
    orden_visita: orden,
    estado_visita: visitado ? "visitado" : "pendiente",
    es_siguiente: siguiente,
    latitud: 4.6,
    longitud: -74.1,
  };
}

function configurar(overrides = {}) {
  const pendientes = [
    destino(1, "Alamo", 1, { siguiente: true }),
    destino(2, "Bambu", 2),
    destino(3, "Caobo", 3),
  ];

  mocks.useApp.mockReturnValue({
    recorridoActivo: {
      id: 1,
      nombre: "Ruta de prueba",
      estado: "en_curso",
      modalidad: "distancia",
      destinos: pendientes,
    },
    ruta: {
      estado: "en_curso",
      modalidad: "distancia",
      distancia_total: 1200,
      tiempo_estimado: 600,
      destinos: pendientes,
      siguiente_destino: pendientes[0],
      tramos: [],
      proveedor_ruta: "osrm",
      version: 1,
      advertencias: [],
      stale: false,
    },
    ubicacionActual: null,
    siguiendo: false,
    seleccionadas: [],
    idsEnRuta: new Set(pendientes.map((item) => item.direccion_id)),
    destinosPendientes: pendientes,
    destinosVisitados: [],
    ocupado: null,
    recalculando: false,
    obteniendoUbicacion: false,
    cambiarEstado: vi.fn(),
    recalcular: vi.fn(),
    usarMiUbicacion: vi.fn(),
    marcarVisitado: vi.fn(),
    eliminarDestino: vi.fn().mockResolvedValue(undefined),
    agregarDestinos: vi.fn(),
    cerrarRecorrido: vi.fn(),
    notificar: vi.fn(),
    ...overrides,
  });

  return pendientes;
}

describe("ActiveRoute", () => {
  beforeEach(() => {
    mocks.useApp.mockReset();
  });

  it("muestra el próximo destino sin acciones de visitar o navegar", () => {
    configurar();
    render(<ActiveRoute />);

    expect(screen.getByText("Próximo destino")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /visitar/i }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByLabelText("Abrir navegación en Google Maps"),
    ).not.toBeInTheDocument();
  });

  it("marca un destino como visitado al pulsar el check", () => {
    const marcarVisitado = vi.fn();
    configurar({ marcarVisitado });
    render(<ActiveRoute />);

    fireEvent.click(screen.getAllByTitle("Marcar como visitado")[0]);

    expect(marcarVisitado).toHaveBeenCalledWith(1);
  });

  it("quita un destino sin pedir confirmación", () => {
    const eliminarDestino = vi.fn().mockResolvedValue(undefined);
    const confirmar = vi.spyOn(window, "confirm");
    configurar({ eliminarDestino });
    render(<ActiveRoute />);

    fireEvent.click(screen.getAllByTitle("Quitar de la ruta")[0]);

    expect(confirmar).not.toHaveBeenCalled();
    expect(eliminarDestino).toHaveBeenCalledWith(1);
    confirmar.mockRestore();
  });
});
