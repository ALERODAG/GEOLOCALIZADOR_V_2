import { describe, expect, it, vi } from "vitest";

import { CONFIG_DINAMICA, crearPoliticaRecalculo } from "./dinamica";

function crearReloj() {
  let ahora = 100000;
  return {
    ahora: () => ahora,
    avanzar: (ms) => {
      ahora += ms;
    },
    fijar: (valor) => {
      ahora = valor;
    },
  };
}

function crearPlanificador() {
  const tareas = new Map();
  let siguienteId = 1;
  const canceladas = [];

  return {
    programar(fn, ms) {
      const id = siguienteId;
      siguienteId += 1;
      tareas.set(id, { fn, ms });
      return id;
    },
    cancelar(id) {
      canceladas.push(id);
      tareas.delete(id);
    },
    ejecutarTodo() {
      const pendientes = [...tareas.entries()];
      tareas.clear();
      pendientes.forEach(([, tarea]) => tarea.fn());
      return pendientes.map(([, tarea]) => tarea.ms);
    },
    tareas,
    canceladas,
  };
}

const coordenadas = [
  [0, 0],
  [0, 0.01],
];

describe("crearPoliticaRecalculo", () => {
  it("no programa recálculo si está dentro del umbral", () => {
    const reloj = crearReloj();
    const planificador = crearPlanificador();
    const politica = crearPoliticaRecalculo({
      ahora: reloj.ahora,
      programar: planificador.programar,
      cancelar: planificador.cancelar,
    });

    const resultado = politica.evaluar({
      punto: [0.005, 0],
      coordenadas,
      alRecalcular: vi.fn(),
    });

    expect(resultado.motivo).toBe("en_ruta");
    expect(resultado.programado).toBe(false);
    expect(planificador.tareas.size).toBe(0);
  });

  it("programa una sola vez tras una desviación sostenida", () => {
    const reloj = crearReloj();
    const planificador = crearPlanificador();
    const alRecalcular = vi.fn();
    const politica = crearPoliticaRecalculo({
      ahora: reloj.ahora,
      programar: planificador.programar,
      cancelar: planificador.cancelar,
    });

    const primero = politica.evaluar({
      punto: [0.01, 0.005],
      coordenadas,
      alRecalcular,
    });
    const segundo = politica.evaluar({
      punto: [0.011, 0.005],
      coordenadas,
      alRecalcular,
    });

    expect(primero.motivo).toBe("programado");
    expect(segundo.motivo).toBe("esperando");
    expect(planificador.tareas.size).toBe(1);

    const demoras = planificador.ejecutarTodo();
    expect(demoras).toEqual([CONFIG_DINAMICA.debounceRecalculoMs]);
    expect(alRecalcular).toHaveBeenCalledTimes(1);
  });

  it("respeta la frecuencia mínima después de recalcular", () => {
    const reloj = crearReloj();
    const planificador = crearPlanificador();
    const politica = crearPoliticaRecalculo({
      ahora: reloj.ahora,
      programar: planificador.programar,
      cancelar: planificador.cancelar,
    });

    politica.evaluar({
      punto: [0.01, 0.005],
      coordenadas,
      alRecalcular: vi.fn(),
    });
    planificador.ejecutarTodo();

    reloj.avanzar(CONFIG_DINAMICA.intervaloMinimoRecalculoMs - 1000);
    const bloqueado = politica.evaluar({
      punto: [0.01, 0.005],
      coordenadas,
      alRecalcular: vi.fn(),
    });
    expect(bloqueado.motivo).toBe("frecuencia");

    reloj.avanzar(2000);
    const permitido = politica.evaluar({
      punto: [0.01, 0.005],
      coordenadas,
      alRecalcular: vi.fn(),
    });
    expect(permitido.motivo).toBe("programado");
    expect(planificador.tareas.size).toBe(1);
  });

  it("cancela una programación si el usuario vuelve a la ruta", () => {
    const reloj = crearReloj();
    const planificador = crearPlanificador();
    const politica = crearPoliticaRecalculo({
      ahora: reloj.ahora,
      programar: planificador.programar,
      cancelar: planificador.cancelar,
    });

    politica.evaluar({
      punto: [0.01, 0.005],
      coordenadas,
      alRecalcular: vi.fn(),
    });

    const resultado = politica.evaluar({
      punto: [0.005, 0],
      coordenadas,
      alRecalcular: vi.fn(),
    });

    expect(resultado.motivo).toBe("en_ruta");
    expect(planificador.tareas.size).toBe(0);
    expect(planificador.canceladas).toHaveLength(1);
  });

  it("registrarRecalculo cancela el temporizador y actualiza la frecuencia", () => {
    const reloj = crearReloj();
    const planificador = crearPlanificador();
    const politica = crearPoliticaRecalculo({
      ahora: reloj.ahora,
      programar: planificador.programar,
      cancelar: planificador.cancelar,
    });

    politica.evaluar({
      punto: [0.01, 0.005],
      coordenadas,
      alRecalcular: vi.fn(),
    });
    politica.registrarRecalculo();

    expect(planificador.tareas.size).toBe(0);
    const resultado = politica.evaluar({
      punto: [0.01, 0.005],
      coordenadas,
      alRecalcular: vi.fn(),
    });
    expect(resultado.motivo).toBe("frecuencia");
  });
});
