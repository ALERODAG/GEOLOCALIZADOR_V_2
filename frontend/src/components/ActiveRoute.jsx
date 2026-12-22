import { useApp } from "../context/AppContext";
import {
  ETIQUETAS_MODALIDAD,
  formatearDistancia,
  formatearDuracion,
} from "../utils/geo";
import { EstadoBadge } from "./EstadoBadge";
import { Icono } from "./Icono";

function advertenciasUnicas(ruta) {
  if (!ruta) {
    return [];
  }
  const lista = [...(ruta.advertencias || [])];
  if (ruta.stale && !lista.length) {
    lista.push(
      "No se pudo recalcular con el proveedor; se conserva la última ruta válida.",
    );
  }
  return [...new Set(lista)];
}

export function ActiveRoute() {
  const {
    recorridoActivo,
    ruta,
    siguiendo,
    seleccionadas,
    idsEnRuta,
    destinosPendientes,
    destinosVisitados,
    ocupado,
    recalculando,
    obteniendoUbicacion,
    cambiarEstado,
    recalcular,
    usarMiUbicacion,
    marcarVisitado,
    eliminarDestino,
    agregarDestinos,
    cerrarRecorrido,
    limpiarBusqueda,
    notificar,
  } = useApp();

  const estado = ruta?.estado || recorridoActivo?.estado || "borrador";
  const bloqueado = Boolean(ocupado) || recalculando;
  const cerrado = ["finalizado", "cancelado"].includes(estado);
  const total = ruta?.destinos?.length || recorridoActivo?.destinos?.length || 0;
  const progreso = total
    ? Math.round((destinosVisitados.length / total) * 100)
    : 0;
  const siguiente = ruta?.siguiente_destino || destinosPendientes[0] || null;
  const tramoInicial = ruta?.tramos?.[0] || null;
  const nuevasSeleccionadas = seleccionadas.filter((id) => !idsEnRuta.has(id));
  const advertencias = advertenciasUnicas(ruta);

  const finalizar = async () => {
    const confirmado = window.confirm(
      "¿Finalizar el recorrido? Podrás consultarlo en el historial.",
    );
    if (!confirmado) {
      return;
    }
    const finalizado = await cambiarEstado("finalizado");
    if (finalizado) {
      limpiarBusqueda();
      cerrarRecorrido();
    }
  };

  const quitar = async (destino) => {
    await eliminarDestino(destino.direccion_id);
  };

  const agregarSeleccionadas = async () => {
    if (!nuevasSeleccionadas.length) {
      notificar("info", "Las direcciones seleccionadas ya están en la ruta.");
      return;
    }
    await agregarDestinos(seleccionadas);
  };

  return (
    <section className="panel panel-recorrido" aria-labelledby="titulo-recorrido">
      <header className="panel-cabecera panel-cabecera-recorrido">
        <div>
          <p className="panel-eyebrow">Recorrido activo</p>
          <h2 id="titulo-recorrido">{recorridoActivo?.nombre}</h2>
          <div className="recorrido-meta">
            <EstadoBadge estado={estado} />
            <span className="chip chip-suave">
              {ETIQUETAS_MODALIDAD[ruta?.modalidad || recorridoActivo?.modalidad]}
            </span>
          </div>
        </div>
        <button
          type="button"
          className="boton-icono"
          onClick={cerrarRecorrido}
          title="Volver al historial"
          aria-label="Cerrar vista del recorrido"
        >
          <Icono nombre="cerrar" />
        </button>
      </header>

      {!ruta ? (
        <div className="estado-vacio">
          <span className="estado-vacio-icono">
            <Icono nombre="ruta" tamano={24} />
          </span>
          <h3>Ruta sin geometría</h3>
          <p>El recorrido existe, pero aún no se ha calculado.</p>
          <button
            type="button"
            className="boton boton-primario boton-compacto"
            onClick={() => recalcular()}
            disabled={bloqueado}
          >
            <Icono nombre="refrescar" tamano={16} />
            Calcular ahora
          </button>
        </div>
      ) : (
        <>
          <div className="metricas">
            <article className="metrica">
              <span className="metrica-icono">
                <Icono nombre="ruta" tamano={17} />
              </span>
              <strong>{formatearDistancia(ruta.distancia_total)}</strong>
              <small>Distancia total</small>
            </article>
            <article className="metrica">
              <span className="metrica-icono">
                <Icono nombre="reloj" tamano={17} />
              </span>
              <strong>{formatearDuracion(ruta.tiempo_estimado)}</strong>
              <small>Tiempo estimado</small>
            </article>
            <article className="metrica">
              <span className="metrica-icono">
                <Icono nombre="ubicacion" tamano={17} />
              </span>
              <strong>
                {destinosPendientes.length}
                <span className="metrica-total">/{total}</span>
              </strong>
              <small>Destinos pendientes</small>
            </article>
          </div>

          <div className="progreso">
            <div className="progreso-texto">
              <span>Progreso del recorrido</span>
              <strong>{progreso}%</strong>
            </div>
            <div className="progreso-barra">
              <span style={{ width: `${progreso}%` }} />
            </div>
          </div>

          {advertencias.length ? (
            <div className={`aviso ${ruta.stale ? "aviso-advertencia" : ""}`}>
              <Icono nombre="alerta" tamano={18} />
              <div>
                {advertencias.map((advertencia) => (
                  <p key={advertencia}>{advertencia}</p>
                ))}
                {ruta.ruta_estimada ? (
                  <p>
                    Las métricas son estimadas porque el proveedor no devolvió
                    todos los tramos.
                  </p>
                ) : null}
              </div>
            </div>
          ) : null}

          {siguiente ? (
            <article className="proximo-destino">
              <div className="proximo-numero">
                {destinosPendientes.findIndex(
                  (destino) => destino.direccion_id === siguiente.direccion_id,
                ) + 1 || 1}
              </div>
              <div className="proximo-contenido">
                <span className="proximo-eyebrow">Próximo destino</span>
                <strong>{siguiente.nombre}</strong>
                <p>{siguiente.direccion_original}</p>
                {tramoInicial ? (
                  <span className="proximo-tramo">
                    <Icono nombre="navegacion" tamano={14} />
                    {formatearDistancia(tramoInicial.distancia_metros)} ·{" "}
                    {formatearDuracion(tramoInicial.duracion_segundos)}
                  </span>
                ) : null}
              </div>
            </article>
          ) : (
            <div className="aviso aviso-exito">
              <Icono nombre="comprobar" tamano={18} />
              <p>No quedan destinos pendientes en este recorrido.</p>
            </div>
          )}

          <div className="acciones-recorrido">
            {estado === "planificado" ? (
              <button
                type="button"
                className="boton boton-primario boton-ancho"
                onClick={() => cambiarEstado("en_curso")}
                disabled={bloqueado}
              >
                <Icono nombre="reproducir" tamano={17} />
                Iniciar recorrido
              </button>
            ) : null}

            {estado === "en_curso" && siguiendo ? (
              <button
                type="button"
                className="boton boton-secundario boton-ancho"
                onClick={() => cambiarEstado("pausado")}
                disabled={bloqueado}
              >
                <Icono nombre="pausa" tamano={17} />
                Pausar seguimiento
              </button>
            ) : null}

            {estado === "en_curso" && !siguiendo ? (
              <button
                type="button"
                className="boton boton-primario boton-ancho"
                onClick={() => cambiarEstado("en_curso")}
                disabled={bloqueado}
              >
                <Icono nombre="reproducir" tamano={17} />
                Reanudar seguimiento
              </button>
            ) : null}

            {estado === "pausado" ? (
              <button
                type="button"
                className="boton boton-primario boton-ancho"
                onClick={() => cambiarEstado("en_curso")}
                disabled={bloqueado}
              >
                <Icono nombre="reproducir" tamano={17} />
                Reanudar recorrido
              </button>
            ) : null}

            <div className="acciones-fila">
              <button
                type="button"
                className="boton boton-secundario"
                onClick={() => recalcular()}
                disabled={bloqueado || cerrado}
              >
                <Icono
                  nombre="refrescar"
                  tamano={16}
                  className={recalculando ? "girando" : ""}
                />
                {recalculando ? "Recalculando..." : "Recalcular"}
              </button>
              <button
                type="button"
                className="boton boton-secundario"
                onClick={usarMiUbicacion}
                disabled={bloqueado || obteniendoUbicacion || cerrado}
              >
                <Icono
                  nombre="navegacion"
                  tamano={16}
                  className={obteniendoUbicacion ? "girando" : ""}
                />
                Mi ubicación
              </button>
            </div>

            {!cerrado ? (
              <button
                type="button"
                className="boton boton-peligro boton-ancho"
                onClick={finalizar}
                disabled={bloqueado}
              >
                <Icono nombre="finalizar" tamano={17} />
                Finalizar recorrido
              </button>
            ) : null}
          </div>

          <div className={`seguimiento-estado ${siguiendo ? "activo" : ""}`}>
            <span className="seguimiento-punto" />
            <div>
              <strong>{siguiendo ? "Seguimiento GPS activo" : "GPS detenido"}</strong>
              <p>
                {siguiendo
                  ? "Tu ubicación en vivo es el punto de partida. La ruta se actualiza al llegar a un destino o si te desvías."
                  : estado === "en_curso"
                    ? "Pulsa Reanudar seguimiento para volver a seguir tu ubicación en vivo."
                    : "Inicia el recorrido para activar el seguimiento en vivo."}
              </p>
            </div>
          </div>

          {seleccionadas.length ? (
            <button
              type="button"
              className="boton boton-suave boton-ancho"
              onClick={agregarSeleccionadas}
              disabled={bloqueado || cerrado || nuevasSeleccionadas.length === 0}
            >
              <Icono nombre="mas" tamano={16} />
              {nuevasSeleccionadas.length
                ? `Agregar ${nuevasSeleccionadas.length} seleccionadas`
                : "Las seleccionadas ya están en ruta"}
            </button>
          ) : null}

          <div className="destinos-seccion">
            <div className="destinos-cabecera">
              <h3>Destinos pendientes</h3>
              <span className="chip">{destinosPendientes.length}</span>
            </div>
            {!destinosPendientes.length ? (
              <p className="destinos-vacio">Todos los destinos fueron visitados.</p>
            ) : null}
            <div className="destinos-lista">
              {destinosPendientes.map((destino, indice) => (
                <article
                  key={destino.direccion_id}
                  className={`destino-item ${destino.es_siguiente ? "siguiente" : ""}`}
                >
                  <span className="destino-numero">{indice + 1}</span>
                  <div className="destino-info">
                    <strong>{destino.nombre}</strong>
                    <p>{destino.direccion_original}</p>
                  </div>
                  <div className="destino-acciones">
                    <button
                      type="button"
                      className="boton-icono boton-icono-suave"
                      title="Marcar como visitado"
                      onClick={() => marcarVisitado(destino.direccion_id)}
                      disabled={bloqueado || cerrado}
                    >
                      <Icono nombre="comprobar" tamano={15} />
                    </button>
                    <button
                      type="button"
                      className="boton-icono boton-peligro-suave"
                      title="Quitar de la ruta"
                      onClick={() => quitar(destino)}
                      disabled={bloqueado || cerrado}
                    >
                      <Icono nombre="cerrar" tamano={14} />
                    </button>
                  </div>
                </article>
              ))}
            </div>
          </div>

          {destinosVisitados.length ? (
            <div className="destinos-seccion">
              <div className="destinos-cabecera">
                <h3>Visitados</h3>
                <span className="chip chip-exito">{destinosVisitados.length}</span>
              </div>
              <div className="destinos-lista visitados">
                {destinosVisitados.map((destino) => (
                  <article key={destino.direccion_id} className="destino-item visitado">
                    <span className="destino-numero">
                      <Icono nombre="comprobar" tamano={13} />
                    </span>
                    <div className="destino-info">
                      <strong>{destino.nombre}</strong>
                      <p>{destino.direccion_original}</p>
                    </div>
                  </article>
                ))}
              </div>
            </div>
          ) : null}

          <footer className="recorrido-pie">
            <span>
              Proveedor: {ruta.proveedor_ruta || "desconocido"}
              {ruta.ruta_estimada ? " (estimado)" : ""}
            </span>
            <span>Versión {ruta.version}</span>
          </footer>
        </>
      )}
    </section>
  );
}
