import { useState } from "react";

import { useApp } from "../context/AppContext";
import {
  ETIQUETAS_MODALIDAD,
  formatearDistancia,
  formatearDuracion,
  formatearFecha,
} from "../utils/geo";
import { EstadoBadge } from "./EstadoBadge";
import { Icono } from "./Icono";

function nombrePorDefecto() {
  const fecha = new Intl.DateTimeFormat("es-CO", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date());
  return `Recorrido ${fecha}`;
}

export function RoutePlanner() {
  const {
    direcciones,
    recorridos,
    seleccionadas,
    origen,
    cargandoRecorridos,
    ocupado,
    obteniendoUbicacion,
    crearRecorrido,
    abrirRecorrido,
    eliminarRecorrido,
    usarMiUbicacion,
    notificar,
  } = useApp();

  const [nombre, setNombre] = useState(nombrePorDefecto);
  const [modalidad, setModalidad] = useState("distancia");
  const [volverOrigen, setVolverOrigen] = useState(false);

  const seleccionadasDetalle = direcciones.filter((direccion) =>
    seleccionadas.includes(direccion.id),
  );
  const puedeCrear =
    seleccionadas.length > 0 && !ocupado && Boolean(nombre.trim());

  const enviar = async (evento) => {
    evento.preventDefault();
    if (!puedeCrear) {
      return;
    }
    await crearRecorrido({
      nombre: nombre.trim(),
      modalidad,
      volverOrigen,
    });
  };

  const borrar = async (evento, recorrido) => {
    evento.stopPropagation();
    const confirmado = window.confirm(
      `¿Eliminar el recorrido "${recorrido.nombre}"? Esta acción no se puede deshacer.`,
    );
    if (!confirmado) {
      return;
    }
    try {
      await eliminarRecorrido(recorrido.id);
    } catch (error) {
      notificar("error", error.message);
    }
  };

  return (
    <section className="panel panel-recorrido" aria-labelledby="titulo-planificar">
      <header className="panel-cabecera">
        <div>
          <p className="panel-eyebrow">Optimiza tu día</p>
          <h2 id="titulo-planificar">Nuevo recorrido</h2>
        </div>
        <span className="panel-icono">
          <Icono nombre="ruta" tamano={22} />
        </span>
      </header>

      <form className="planificador" onSubmit={enviar}>
        <div className="campo">
          <label htmlFor="nombre-recorrido">Nombre</label>
          <input
            id="nombre-recorrido"
            value={nombre}
            onChange={(evento) => setNombre(evento.target.value)}
            maxLength={150}
            placeholder="Ruta de entregas"
          />
        </div>

        <div className="campo">
          <span className="campo-etiqueta">Modalidad</span>
          <div className="segmentado" role="group" aria-label="Modalidad de optimización">
            {Object.entries(ETIQUETAS_MODALIDAD).map(([valor, etiqueta]) => (
              <button
                key={valor}
                type="button"
                className={modalidad === valor ? "activo" : ""}
                onClick={() => setModalidad(valor)}
                aria-pressed={modalidad === valor}
              >
                <Icono
                  nombre={valor === "distancia" ? "ruta" : "reloj"}
                  tamano={15}
                />
                {etiqueta}
              </button>
            ))}
          </div>
        </div>

        <label className="interruptor">
          <input
            type="checkbox"
            checked={volverOrigen}
            onChange={(evento) => setVolverOrigen(evento.target.checked)}
          />
          <span className="interruptor-pista" aria-hidden="true">
            <span />
          </span>
          <span>
            Regresar al punto de partida
            <small>El recorrido termina donde comenzó.</small>
          </span>
        </label>

        <div className="origen-card">
          <div className="origen-cabecera">
            <span className="origen-icono">
              <Icono nombre="ubicacion" tamano={17} />
            </span>
            <div>
              <strong>Punto de partida</strong>
              <p>
                {Number(origen.latitud).toFixed(5)},{" "}
                {Number(origen.longitud).toFixed(5)}
              </p>
            </div>
            <button
              type="button"
              className="boton-icono boton-icono-suave"
              onClick={usarMiUbicacion}
              disabled={obteniendoUbicacion}
              title="Usar mi ubicación actual"
            >
              <Icono
                nombre="navegacion"
                tamano={16}
                className={obteniendoUbicacion ? "girando" : ""}
              />
            </button>
          </div>
          <p className="origen-ayuda">
            Se toma siempre de tu ubicación actual en línea.
          </p>
        </div>

        <div className="seleccion-planificador">
          <div className="seleccion-planificador-cabecera">
            <strong>{seleccionadas.length} destinos seleccionados</strong>
            <span className="chip">{seleccionadas.length}/200</span>
          </div>
          {seleccionadasDetalle.length ? (
            <div className="seleccion-chips">
              {seleccionadasDetalle.slice(0, 5).map((direccion) => (
                <span key={direccion.id} className="chip chip-suave">
                  {direccion.nombre}
                </span>
              ))}
              {seleccionadasDetalle.length > 5 ? (
                <span className="chip chip-suave">
                  +{seleccionadasDetalle.length - 5}
                </span>
              ) : null}
            </div>
          ) : (
            <p className="seleccion-vacia">
              Marca direcciones en el panel izquierdo para comenzar.
            </p>
          )}
        </div>

        <button
          type="submit"
          className="boton boton-primario boton-ancho boton-grande"
          disabled={!puedeCrear}
        >
          <Icono nombre="rayo" tamano={18} />
          {ocupado === "crear" ? "Optimizando..." : "Crear y optimizar ruta"}
        </button>
      </form>

      <div className="historial">
        <div className="historial-cabecera">
          <h3>
            <Icono nombre="historial" tamano={17} />
            Recorridos recientes
          </h3>
          {cargandoRecorridos ? <span className="cargador cargador-mini" /> : null}
        </div>

        {!cargandoRecorridos && !recorridos.length ? (
          <p className="historial-vacio">Todavía no tienes recorridos guardados.</p>
        ) : null}

        <div className="historial-lista">
          {recorridos.map((recorrido) => (
            <article key={recorrido.id} className="historial-card">
              <button
                type="button"
                className="historial-principal"
                onClick={() => abrirRecorrido(recorrido.id)}
                disabled={Boolean(ocupado)}
              >
                <span className="historial-titulo">
                  <strong>{recorrido.nombre}</strong>
                  <EstadoBadge estado={recorrido.estado} />
                </span>
                <span className="historial-meta">
                  {formatearDistancia(recorrido.distancia_total)}
                  <span className="punto-separador">·</span>
                  {formatearDuracion(recorrido.tiempo_estimado)}
                  <span className="punto-separador">·</span>
                  {formatearFecha(recorrido.fecha_creacion)}
                </span>
              </button>
              <span className="historial-acciones">
                {ocupado === `abrir-${recorrido.id}` ? (
                  <span className="cargador cargador-mini" />
                ) : (
                  <button
                    type="button"
                    className="boton-icono boton-peligro-suave"
                    title="Eliminar recorrido"
                    onClick={(evento) => borrar(evento, recorrido)}
                    disabled={Boolean(ocupado)}
                  >
                    <Icono nombre="basura" tamano={15} />
                  </button>
                )}
              </span>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}
