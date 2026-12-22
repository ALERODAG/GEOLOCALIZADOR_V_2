import { useEffect } from "react";

import { Icono } from "./Icono";

export function Modal({ titulo, descripcion, onCerrar, children, ancho = "normal" }) {
  useEffect(() => {
    const alPresionar = (evento) => {
      if (evento.key === "Escape") {
        onCerrar();
      }
    };
    document.addEventListener("keydown", alPresionar);
    const overflowAnterior = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", alPresionar);
      document.body.style.overflow = overflowAnterior;
    };
  }, [onCerrar]);

  return (
    <div
      className="modal-fondo"
      role="presentation"
      onMouseDown={(evento) => {
        if (evento.target === evento.currentTarget) {
          onCerrar();
        }
      }}
    >
      <section
        className={`modal modal-${ancho}`}
        role="dialog"
        aria-modal="true"
        aria-labelledby="modal-titulo"
      >
        <header className="modal-cabecera">
          <div>
            <h2 id="modal-titulo">{titulo}</h2>
            {descripcion ? <p>{descripcion}</p> : null}
          </div>
          <button
            type="button"
            className="boton-icono"
            onClick={onCerrar}
            aria-label="Cerrar"
          >
            <Icono nombre="cerrar" />
          </button>
        </header>
        <div className="modal-cuerpo">{children}</div>
      </section>
    </div>
  );
}
