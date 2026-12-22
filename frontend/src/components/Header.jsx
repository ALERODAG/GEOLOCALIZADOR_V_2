import { useApp } from "../context/AppContext";
import { EstadoBadge } from "./EstadoBadge";
import { Icono } from "./Icono";

export function Header() {
  const { recorridoActivo, ruta, siguiendo, recalculando } = useApp();

  return (
    <header className="topbar">
      <div className="marca">
        <span className="marca-logo">
          <Icono nombre="ruta" tamano={24} />
        </span>
        <div>
          <h1>Rutas Inteligentes</h1>
          <p>Optimización personal de recorridos</p>
        </div>
      </div>

      <div className="topbar-estado">
        {recalculando ? (
          <span className="estado-sistema estado-trabajando">
            <span className="cargador cargador-mini" />
            Recalculando
          </span>
        ) : null}
        {recorridoActivo ? (
          <>
            <span className="topbar-recorrido">{recorridoActivo.nombre}</span>
            <EstadoBadge estado={ruta?.estado || recorridoActivo.estado} />
            <span className={`estado-sistema ${siguiendo ? "estado-ok" : ""}`}>
              <span className="estado-sistema-punto" />
              {siguiendo ? "GPS activo" : "GPS inactivo"}
            </span>
          </>
        ) : (
          <span className="estado-sistema">
            <span className="estado-sistema-punto" />
            Base local conectada
          </span>
        )}
      </div>
    </header>
  );
}
