import { useCallback, useEffect, useRef, useState } from "react";

const IDIOMAS = ["es-CO", "es-419", "es-ES"];
const MAX_REINICIOS = 6;
const REINICIO_MS = 150;

function obtenerConstructor() {
  if (typeof window === "undefined") {
    return null;
  }
  return window.SpeechRecognition || window.webkitSpeechRecognition || null;
}

function contextoPermitido() {
  if (typeof window === "undefined") {
    return false;
  }
  return window.isSecureContext !== false;
}

function mensajeError(codigo) {
  switch (codigo) {
    case "not-allowed":
    case "service-not-allowed":
      return "Permiso de micrófono denegado. Habilítalo en el navegador.";
    case "audio-capture":
      return "No se encontró un micrófono disponible.";
    case "network":
      return "La búsqueda por voz necesita conexión a internet.";
    case "no-speech":
      return "No se detectó voz. Inténtalo de nuevo.";
    case "language-not-supported":
      return "El idioma de búsqueda por voz no es compatible con este navegador.";
    case "insecure-context":
      return "La búsqueda por voz requiere HTTPS o abrir la app en localhost.";
    default:
      return "No fue posible escuchar la búsqueda por voz.";
  }
}

export function useBusquedaPorVoz({
  alIniciar,
  alParcial,
  alTranscribir,
  alCommit,
  alCancelar,
  alError,
}) {
  const callbacksRef = useRef({});
  callbacksRef.current = {
    alIniciar,
    alParcial,
    alTranscribir,
    alCommit,
    alCancelar,
    alError,
  };

  const reconocimientoRef = useRef(null);
  const temporizadorRef = useRef(null);
  const transcripcionRef = useRef("");
  const parcialRef = useRef("");
  const commitRef = useRef(false);
  const presionandoRef = useRef(false);
  const canceladoRef = useRef(false);
  const reiniciosRef = useRef(0);
  const [escuchando, setEscuchando] = useState(false);

  const limpiarTemporizador = useCallback(() => {
    if (temporizadorRef.current) {
      clearTimeout(temporizadorRef.current);
      temporizadorRef.current = null;
    }
  }, []);

  const detener = useCallback(() => {
    limpiarTemporizador();
    presionandoRef.current = false;
    if (commitRef.current) {
      return;
    }
    const reconocimiento = reconocimientoRef.current;
    if (!reconocimiento) {
      const texto = (transcripcionRef.current || parcialRef.current).trim();
      transcripcionRef.current = "";
      parcialRef.current = "";
      setEscuchando(false);
      if (texto && !canceladoRef.current) {
        callbacksRef.current.alCommit?.(texto);
      }
      return;
    }
    commitRef.current = true;
    setEscuchando(false);
    try {
      reconocimiento.stop();
    } catch {
      reconocimientoRef.current = null;
    }
  }, [limpiarTemporizador]);

  const iniciarCon = useCallback((idioma, intento = 0) => {
    const Constructor = obtenerConstructor();
    if (!Constructor) {
      callbacksRef.current.alError?.(
        "La búsqueda por voz no está disponible en este navegador.",
      );
      return;
    }

    const reconocimiento = new Constructor();
    reconocimiento.lang = idioma;
    reconocimiento.continuous = false;
    reconocimiento.interimResults = true;
    reconocimiento.maxAlternatives = 3;

    reconocimiento.onresult = (evento) => {
      const resultados = evento.results || [];
      let final = "";
      let parcial = "";
      for (let i = evento.resultIndex ?? 0; i < resultados.length; i += 1) {
        const resultado = resultados[i];
        let mejor = resultado?.[0];
        for (let j = 1; j < (resultado?.length ?? 0); j += 1) {
          const candidato = resultado[j];
          if ((candidato?.confidence ?? 0) > (mejor?.confidence ?? 0)) {
            mejor = candidato;
          }
        }
        const fragmento = mejor?.transcript ?? "";
        if (resultado?.isFinal) {
          final += fragmento;
        } else {
          parcial += fragmento;
        }
      }
      if (final.trim()) {
        transcripcionRef.current =
          `${transcripcionRef.current} ${final.trim()}`.trim();
        callbacksRef.current.alTranscribir?.(final.trim());
      }
      const acumulado = `${transcripcionRef.current} ${parcial}`.trim();
      if (acumulado) {
        parcialRef.current = acumulado;
        callbacksRef.current.alParcial?.(acumulado);
      }
    };

    reconocimiento.onerror = (evento) => {
      console.warn("Error de búsqueda por voz:", evento.error);
      const indice = IDIOMAS.indexOf(idioma);
      if (evento.error === "no-speech" && presionandoRef.current) {
        return;
      }
      if (
        evento.error === "language-not-supported" &&
        indice < IDIOMAS.length - 1
      ) {
        reconocimiento.onend = null;
        reconocimiento.onerror = null;
        reconocimiento.abort();
        reconocimientoRef.current = null;
        parcialRef.current = "";
        callbacksRef.current.alCancelar?.();
        iniciarCon(IDIOMAS[indice + 1]);
        return;
      }
      if (evento.error === "network" && intento < 2) {
        reconocimiento.onend = null;
        reconocimiento.onerror = null;
        reconocimiento.abort();
        reconocimientoRef.current = null;
        parcialRef.current = "";
        callbacksRef.current.alCancelar?.();
        temporizadorRef.current = setTimeout(() => {
          temporizadorRef.current = null;
          if (presionandoRef.current) {
            iniciarCon(idioma, intento + 1);
          }
        }, 600);
        return;
      }
      canceladoRef.current = true;
      presionandoRef.current = false;
      reconocimientoRef.current = null;
      setEscuchando(false);
      commitRef.current = false;
      transcripcionRef.current = "";
      parcialRef.current = "";
      callbacksRef.current.alCancelar?.();
      callbacksRef.current.alError?.(
        evento.error === "network"
          ? "El servicio de voz no responde. Escribe el conjunto en el cuadro de texto."
          : mensajeError(evento.error),
        evento.error,
      );
    };

    reconocimiento.onend = () => {
      reconocimientoRef.current = null;

      if (
        presionandoRef.current &&
        !canceladoRef.current &&
        reiniciosRef.current < MAX_REINICIOS
      ) {
        reiniciosRef.current += 1;
        parcialRef.current = "";
        temporizadorRef.current = setTimeout(() => {
          temporizadorRef.current = null;
          if (presionandoRef.current && !canceladoRef.current) {
            iniciarCon(idioma);
          }
        }, REINICIO_MS);
        return;
      }

      const texto = (transcripcionRef.current || parcialRef.current).trim();
      const cancelado = canceladoRef.current;
      setEscuchando(false);
      commitRef.current = false;
      presionandoRef.current = false;
      transcripcionRef.current = "";
      parcialRef.current = "";
      if (!cancelado && texto) {
        callbacksRef.current.alCommit?.(texto);
      }
    };

    reconocimientoRef.current = reconocimiento;
    setEscuchando(true);
    try {
      reconocimiento.start();
    } catch (error) {
      reconocimientoRef.current = null;
      setEscuchando(false);
      presionandoRef.current = false;
      const codigo = error.name || error.message;
      callbacksRef.current.alError?.(mensajeError(codigo), codigo);
    }
  }, []);

  const iniciar = useCallback(() => {
    if (reconocimientoRef.current) {
      return;
    }
    if (!obtenerConstructor()) {
      callbacksRef.current.alError?.(
        "La búsqueda por voz no está disponible en este navegador.",
      );
      return;
    }
    if (!contextoPermitido()) {
      callbacksRef.current.alError?.(
        mensajeError("insecure-context"),
        "insecure-context",
      );
      return;
    }

    limpiarTemporizador();
    transcripcionRef.current = "";
    parcialRef.current = "";
    commitRef.current = false;
    canceladoRef.current = false;
    presionandoRef.current = true;
    reiniciosRef.current = 0;
    callbacksRef.current.alIniciar?.();
    iniciarCon(IDIOMAS[0]);
  }, [iniciarCon, limpiarTemporizador]);

  useEffect(
    () => () => {
      limpiarTemporizador();
      presionandoRef.current = false;
      canceladoRef.current = true;
      const reconocimiento = reconocimientoRef.current;
      if (reconocimiento) {
        reconocimiento.onend = null;
        reconocimiento.onerror = null;
        try {
          reconocimiento.stop();
        } catch {
          reconocimiento.abort?.();
        }
        reconocimientoRef.current = null;
      }
      commitRef.current = false;
      transcripcionRef.current = "";
      parcialRef.current = "";
    },
    [limpiarTemporizador],
  );

  return {
    escuchando,
    soportado: Boolean(obtenerConstructor()) && contextoPermitido(),
    iniciar,
    detener,
  };
}
