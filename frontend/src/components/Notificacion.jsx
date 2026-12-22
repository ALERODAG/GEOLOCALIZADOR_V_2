import { useApp } from "../context/AppContext";
import { Icono } from "./Icono";

const ICONOS = {
  exito: "comprobar",
  error: "alerta",
  advertencia: "alerta",
  info: "info",
};

export function Notificacion() {
  const { notificacion, cerrarNotificacion } = useApp();

  if (!notificacion) {
    return null;
  }

  return (
    <div
      className={`notificacion notificacion-${notificacion.tipo}`}
      role="status"
      aria-live="polite"
    >
      <span className="notificacion-icono">
        <Icono nombre={ICONOS[notificacion.tipo] || "info"} tamano={20} />
      </span>
      <p>{notificacion.mensaje}</p>
      <button
        type="button"
        className="boton-icono"
        onClick={cerrarNotificacion}
        aria-label="Cerrar notificación"
      >
        <Icono nombre="cerrar" tamano={16} />
      </button>
    </div>
  );
}
