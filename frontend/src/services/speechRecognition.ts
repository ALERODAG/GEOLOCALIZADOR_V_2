import { useCallback, useEffect, useState, useRef } from "react";

export interface VoiceRecognitionState {
  listening: boolean;
  recognizedText: string;
  error: string | null;
}

export function useVoiceRecognition() {
  const [listening, setListening] = useState<boolean>(false);
  const [recognizedText, setRecognizedText] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [isMobile, setIsMobile] = useState<boolean>(false);
  const reconocimientoRef = useRef<any>(null);

  // Detectar dispositivo móvil
  useEffect(() => {
    setIsMobile(/Mobi|Android|iPhone|iPad/.test((navigator as any).userAgent));
  }, []);

  const iniciarReconocimiento = useCallback(() => {
    if (
      "SpeechRecognition" in window ||
      "webkitSpeechRecognition" in window
    ) {
      const Recognizer =
        "webkitSpeechRecognition" in window
          ? (window as any).webkitSpeechRecognition
          : (window as any).SpeechRecognition;

      reconocimientoRef.current = new Recognizer();

      reconocimientoRef.current.lang = "es-CO";
      reconocimientoRef.current.interimResults = false;
      reconocimientoRef.current.maxAlternatives = 1;

      setListening(true);
      setRecognizedText("");
      setError(null);

      reconocimientoRef.current.start();

      const manejadorResultados = useCallback(
        (event: any) => {
          const transcript = event.results[0]?.[0]?.transcript;
          if (transcript) {
            setRecognizedText(transcript);
          }
        },
        [],
      );

      reconocimientoRef.current.onresult = manejadorResultados;

      reconocimientoRef.current.onerror = (event: { error: string }) => {
        setError(`Error de reconocimiento: ${event.error}`);
        setListening(false);
      };

      reconocimientoRef.current.onend = () => {
        setListening(false);
      };
    } else {
      setError("El reconocimiento de voz no está soportado en este navegador");
    }
  }, []);

  const detenerReconocimiento = useCallback(() => {
    if (reconocimientoRef.current) {
      reconocimientoRef.current.stop();
      reconocimientoRef.current = null;
    }
    setListening(false);
    setRecognizedText("");
  }, []);

  const iniciarEscuchaSostenida = useCallback(() => {
    if (isMobile) {
      iniciarReconocimiento();
      return;
    }

    setListening(true);
    iniciarReconocimiento();

    // Configurar timeout para auto-detener después de 10 segundos
    const timeoutId = setTimeout(() => {
      detenerReconocimiento();
    }, 10000);

    return timeoutId;
  }, [isMobile]);

  const cancelarSostenida = useCallback(() => {
    detenerReconocimiento();
  }, []);

  return {
    listening,
    recognizedText,
    error,
    setError,
    setRecognizedText,
    iniciarReconocimiento,
    detenerReconocimiento,
    iniciarEscuchaSostenida,
    cancelarSostenida,
    isMobile,
  };
}