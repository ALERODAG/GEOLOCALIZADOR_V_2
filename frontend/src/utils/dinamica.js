import { distanciaAPolilineaMetros } from "./geo";

export const CONFIG_DINAMICA = Object.freeze({
  umbralDesviacionMetros: 60,
  intervaloMinimoRecalculoMs: 10000,
  debounceRecalculoMs: 1500,
  intervaloPersistenciaUbicacionMs: 4000,
  radioLlegadaMetros: 50,
});

export function crearPoliticaRecalculo({
  umbralMetros = CONFIG_DINAMICA.umbralDesviacionMetros,
  intervaloMinimoMs = CONFIG_DINAMICA.intervaloMinimoRecalculoMs,
  debounceMs = CONFIG_DINAMICA.debounceRecalculoMs,
  ahora = () => Date.now(),
  programar = (fn, ms) => setTimeout(fn, ms),
  cancelar = (id) => clearTimeout(id),
} = {}) {
  let ultimoRecalculo = 0;
  let temporizador = null;

  const cancelarTemporizador = () => {
    if (temporizador !== null) {
      cancelar(temporizador);
      temporizador = null;
    }
  };

  return {
    evaluar({ punto, coordenadas, alRecalcular, ahoraMs = ahora() }) {
      const desviacion = distanciaAPolilineaMetros(punto, coordenadas);

      if (desviacion <= umbralMetros) {
        cancelarTemporizador();
        return { programado: false, motivo: "en_ruta", desviacion };
      }

      if (temporizador !== null) {
        return { programado: true, motivo: "esperando", desviacion };
      }

      if (ahoraMs - ultimoRecalculo < intervaloMinimoMs) {
        return { programado: false, motivo: "frecuencia", desviacion };
      }

      temporizador = programar(() => {
        temporizador = null;
        ultimoRecalculo = ahora();
        alRecalcular();
      }, debounceMs);

      return { programado: true, motivo: "programado", desviacion };
    },
    registrarRecalculo() {
      ultimoRecalculo = ahora();
      cancelarTemporizador();
    },
    reiniciar() {
      ultimoRecalculo = 0;
      cancelarTemporizador();
    },
    cancelar: cancelarTemporizador,
    get ultimoRecalculo() {
      return ultimoRecalculo;
    },
  };
}
