import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { useBusquedaPorVoz } from "./useBusquedaPorVoz";

class ReconocimientoFalso {
  constructor() {
    this.lang = "";
    this.continuous = null;
    this.interimResults = null;
    this.onresult = null;
    this.onerror = null;
    this.onend = null;
    this.start = vi.fn();
    this.stop = vi.fn();
    this.abort = vi.fn();
    ReconocimientoFalso.instancias.push(this);
  }
}
ReconocimientoFalso.instancias = [];

function instalar() {
  ReconocimientoFalso.instancias = [];
  Object.defineProperty(window, "SpeechRecognition", {
    configurable: true,
    value: ReconocimientoFalso,
  });
}

describe("useBusquedaPorVoz", () => {
  const descriptorOriginal = Object.getOwnPropertyDescriptor(
    window,
    "SpeechRecognition",
  );

  afterEach(() => {
    if (descriptorOriginal) {
      Object.defineProperty(window, "SpeechRecognition", descriptorOriginal);
    } else {
      delete window.SpeechRecognition;
    }
  });

  it("transcribe usando español y configura la búsqueda", async () => {
    instalar();
    const alTranscribir = vi.fn();
    const { result, unmount } = renderHook(() =>
      useBusquedaPorVoz({ alTranscribir, alError: vi.fn() }),
    );

    expect(result.current.soportado).toBe(true);
    act(() => result.current.iniciar());

    const reconocimiento = ReconocimientoFalso.instancias[0];
    expect(reconocimiento.lang).toBe("es-CO");
    expect(reconocimiento.continuous).toBe(false);
    expect(reconocimiento.interimResults).toBe(true);
    expect(reconocimiento.start).toHaveBeenCalled();
    expect(result.current.escuchando).toBe(true);

    act(() =>
      reconocimiento.onresult({
        resultIndex: 0,
        results: [{ 0: { transcript: "  Caobo  " }, isFinal: true }],
      }),
    );
    expect(alTranscribir).toHaveBeenCalledWith("Caobo");

    act(() => result.current.detener());
    act(() => reconocimiento.onend());
    expect(result.current.escuchando).toBe(false);

    unmount();
  });

  it("muestra resultados parciales mientras se habla", () => {
    instalar();
    const alParcial = vi.fn();
    const alTranscribir = vi.fn();
    const { result, unmount } = renderHook(() =>
      useBusquedaPorVoz({ alParcial, alTranscribir, alError: vi.fn() }),
    );

    act(() => result.current.iniciar());
    const reconocimiento = ReconocimientoFalso.instancias[0];

    act(() =>
      reconocimiento.onresult({
        resultIndex: 0,
        results: [{ 0: { transcript: "garde" }, isFinal: false }],
      }),
    );

    expect(alParcial).toHaveBeenCalledWith("garde");
    expect(alTranscribir).not.toHaveBeenCalled();

    unmount();
  });

  it("al soltar entrega lo escuchado para agregarlo", () => {
    instalar();
    const alCommit = vi.fn();
    const alCancelar = vi.fn();
    const { result, unmount } = renderHook(() =>
      useBusquedaPorVoz({ alCommit, alCancelar, alError: vi.fn() }),
    );

    act(() => result.current.iniciar());
    const reconocimiento = ReconocimientoFalso.instancias[0];
    act(() =>
      reconocimiento.onresult({
        resultIndex: 0,
        results: [{ 0: { transcript: "gardenia dos" }, isFinal: false }],
      }),
    );

    act(() => result.current.detener());
    expect(reconocimiento.stop).toHaveBeenCalled();
    expect(alCancelar).not.toHaveBeenCalled();
    expect(alCommit).not.toHaveBeenCalled();

    act(() => reconocimiento.onend());
    expect(alCommit).toHaveBeenCalledWith("gardenia dos");

    unmount();
  });

  it("reinicia la escucha si el navegador la corta mientras se mantiene presionado", () => {
    vi.useFakeTimers();
    instalar();
    const alCommit = vi.fn();
    const { result, unmount } = renderHook(() =>
      useBusquedaPorVoz({ alCommit, alError: vi.fn() }),
    );

    act(() => result.current.iniciar());
    expect(ReconocimientoFalso.instancias).toHaveLength(1);

    act(() => ReconocimientoFalso.instancias[0].onend());
    expect(alCommit).not.toHaveBeenCalled();

    act(() => vi.advanceTimersByTime(150));
    expect(ReconocimientoFalso.instancias).toHaveLength(2);
    expect(ReconocimientoFalso.instancias[1].lang).toBe("es-CO");

    unmount();
    vi.useRealTimers();
  });

  it("detiene el reconocimiento al desmontar", () => {
    instalar();
    const { result, unmount } = renderHook(() =>
      useBusquedaPorVoz({ alTranscribir: vi.fn(), alError: vi.fn() }),
    );

    act(() => result.current.iniciar());
    const reconocimiento = ReconocimientoFalso.instancias[0];
    unmount();

    expect(reconocimiento.stop).toHaveBeenCalled();
  });

  it("reintenta con otro idioma si no es compatible", () => {
    instalar();
    const alError = vi.fn();
    const { result } = renderHook(() =>
      useBusquedaPorVoz({ alTranscribir: vi.fn(), alError }),
    );

    act(() => result.current.iniciar());
    act(() =>
      ReconocimientoFalso.instancias[0].onerror({
        error: "language-not-supported",
      }),
    );

    expect(ReconocimientoFalso.instancias).toHaveLength(2);
    expect(ReconocimientoFalso.instancias[1].lang).toBe("es-419");
    expect(alError).not.toHaveBeenCalled();
  });

  it("explica cuando el micrófono está bloqueado", () => {
    instalar();
    const alError = vi.fn();
    const { result } = renderHook(() =>
      useBusquedaPorVoz({ alTranscribir: vi.fn(), alError }),
    );

    act(() => result.current.iniciar());
    act(() =>
      ReconocimientoFalso.instancias[0].onerror({ error: "not-allowed" }),
    );

    expect(alError).toHaveBeenCalledWith(
      "Permiso de micrófono denegado. Habilítalo en el navegador.",
      "not-allowed",
    );
  });

  it("reintenta automáticamente ante un error de red", () => {
    vi.useFakeTimers();
    instalar();
    const alError = vi.fn();
    const { result, unmount } = renderHook(() =>
      useBusquedaPorVoz({ alTranscribir: vi.fn(), alError }),
    );

    act(() => result.current.iniciar());
    act(() =>
      ReconocimientoFalso.instancias[0].onerror({ error: "network" }),
    );
    expect(alError).not.toHaveBeenCalled();

    act(() => vi.advanceTimersByTime(600));
    expect(ReconocimientoFalso.instancias).toHaveLength(2);
    expect(alError).not.toHaveBeenCalled();

    unmount();
    vi.useRealTimers();
  });

  it("avisa si el contexto no es seguro", () => {
    instalar();
    const descriptorSeguro = Object.getOwnPropertyDescriptor(
      window,
      "isSecureContext",
    );
    Object.defineProperty(window, "isSecureContext", {
      configurable: true,
      value: false,
    });
    const alError = vi.fn();
    const { result } = renderHook(() =>
      useBusquedaPorVoz({ alTranscribir: vi.fn(), alError }),
    );

    expect(result.current.soportado).toBe(false);
    act(() => result.current.iniciar());
    expect(alError).toHaveBeenCalledWith(
      "La búsqueda por voz requiere HTTPS o abrir la app en localhost.",
      "insecure-context",
    );

    if (descriptorSeguro) {
      Object.defineProperty(window, "isSecureContext", descriptorSeguro);
    } else {
      delete window.isSecureContext;
    }
  });

  it("avisa si el navegador no soporta voz", () => {
    delete window.SpeechRecognition;
    delete window.webkitSpeechRecognition;
    const alError = vi.fn();
    const { result } = renderHook(() =>
      useBusquedaPorVoz({ alTranscribir: vi.fn(), alError }),
    );

    expect(result.current.soportado).toBe(false);
    act(() => result.current.iniciar());
    expect(alError).toHaveBeenCalled();
  });
});
