import { useEffect } from "react";
import { Home } from "./src/pages/Home";
import "./src/styles.css";

export function App() {
  useEffect(() => {
    // Verificar PWA y registro de service worker
    if ("serviceWorker" in navigator) {
      window.addEventListener("load", () => {
        navigator.serviceWorker.register("/service-worker.js").then(
          (registration) => {
            console.log("ServiceWorker registrado:", registration);
          },
          (registrationError) => {
            console.log("Error al registrar ServiceWorker:", registrationError);
          }
        );
      });
    }
  }, []);

  return <Home />;
}