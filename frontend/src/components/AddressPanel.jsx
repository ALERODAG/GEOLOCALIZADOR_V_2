import { useEffect, useMemo, useRef, useState } from "react";

import { useApp } from "../context/AppContext";
import { conjuntosApi } from "../services/api";
import { AddressForm } from "./AddressForm";
import { Icono } from "./Icono";

const normalizarTexto = (texto) =>
  String(texto || "")
    .normalize("NFD")
    .replace(/\p{Diacritic}/gu, "")
    .toLowerCase();

export function AddressPanel() {
  const {
    direcciones,
    seleccionadas,
    recorridoActivo,
    idsEnRuta,
    cargandoDirecciones,
    ocupado,
    alternarSeleccion,
    eliminarDireccion,
    cargarDirecciones,
    agregarDestinos,
    agregarDireccionRapida,
    notificar,
  } = useApp();

  const [busqueda, setBusqueda] = useState("");
  const [textoRapido, setTextoRapido] = useState("");
  const [sugerencias, setSugerencias] = useState([]);
  const [buscandoConjuntos, setBuscandoConjuntos] = useState(false);
  const [conjuntoSeleccionado, setConjuntoSeleccionado] = useState(null);
  const [direccionEditando, setDireccionEditando] = useState(null);
  const capturaRef = useRef(null);

  useEffect(() => {
    const termino = textoRapido.trim();
    if (conjuntoSeleccionado || termino.length < 2) {
      setSugerencias([]);
      setBuscandoConjuntos(false);
      return undefined;
    }

    const controlador = new AbortController();
    const temporizador = setTimeout(async () => {
      setBuscandoConjuntos(true);
      try {
        const { data } = await conjuntosApi.buscar(termino, {
          limit: 8,
          signal: controlador.signal,
        });
        setSugerencias(Array.isArray(data?.items) ? data.items : []);
      } catch (error) {
        if (!error?.cancelada) {
          setSugerencias([]);
        }
      } finally {
        if (!controlador.signal.aborted) {
          setBuscandoConjuntos(false);
        }
      }
    }, 250);

    return () => {
      clearTimeout(temporizador);
      controlador.abort();
    };
  }, [textoRapido, conjuntoSeleccionado]);

  const textoDeConjunto = (conjunto) =>
    conjunto.etapa
      ? `Conjunto ${conjunto.nombre}, Ciudad Verde, Soacha, Cundinamarca`
      : conjunto.referencia || conjunto.nombre;

  const seleccionarConjunto = (conjunto) => {
    setConjuntoSeleccionado(conjunto);
    setTextoRapido(textoDeConjunto(conjunto));
    setSugerencias([]);
    capturaRef.current?.focus();
  };

  const cambiarTextoRapido = (evento) => {
    setConjuntoSeleccionado(null);
    setTextoRapido(evento.target.value);
  };

  const filtradas = useMemo(() => {
    const termino = normalizarTexto(busqueda.trim());
    if (!termino) {
      return direcciones;
    }
    return direcciones.filter((direccion) =>
      [
        direccion.nombre,
        direccion.direccion_original,
        direccion.direccion_normalizada,
        direccion.ciudad,
        direccion.departamento,
      ].some((valor) => normalizarTexto(valor).includes(termino)),
    );
  }, [busqueda, direcciones]);

  const nuevasSeleccionadas = seleccionadas.filter((id) => !idsEnRuta.has(id));
  const accionBloqueada = Boolean(ocupado);
  const agregando = ocupado === "agregar-direccion";
  const recorridoCerrado = ["finalizado", "cancelado"].includes(
    recorridoActivo?.estado,
  );
  const puedeAgregarARuta = recorridoActivo && !recorridoCerrado;

  const enfocarCaptura = () => capturaRef.current?.focus();

  const enviarRapida = async (evento) => {
    evento.preventDefault();
    if (!textoRapido.trim() || accionBloqueada) {
      return;
    }

    const termino = normalizarTexto(textoRapido.trim());
    const conjuntoElegido =
      conjuntoSeleccionado ||
      sugerencias.find(
        (conjunto) => normalizarTexto(conjunto.nombre) === termino,
      );

    const textoFinal = conjuntoElegido
      ? textoDeConjunto(conjuntoElegido)
      : textoRapido;

    const entrada = conjuntoElegido
      ? {
          texto: textoFinal,
          nombre: conjuntoElegido.etapa
            ? `Conjunto ${conjuntoElegido.nombre}`
            : conjuntoElegido.nombre,
          ...(conjuntoElegido.etapa
            ? { ciudad: "Soacha", departamento: "Cundinamarca" }
            : {}),
          latitud: conjuntoElegido.latitud,
          longitud: conjuntoElegido.longitud,
        }
      : textoRapido;

    const creada = await agregarDireccionRapida(entrada);
    if (creada) {
      setTextoRapido("");
      setConjuntoSeleccionado(null);
      capturaRef.current?.focus();
    }
  };

  const abrirEdicion = (direccion) => {
    setDireccionEditando(direccion);
  };

  const cerrarEdicion = () => {
    setDireccionEditando(null);
  };

  const borrar = async (direccion) => {
    const confirmado = window.confirm(
      `¿Eliminar la dirección "${direccion.nombre}"?`,
    );
    if (!confirmado) {
      return;
    }
    try {
      await eliminarDireccion(direccion.id);
    } catch (error) {
      notificar("error", error.message);
    }
  };

  return (
    <section className="panel panel-direcciones" aria-labelledby="titulo-direcciones">
      <header className="panel-cabecera">
        <div>
          <p className="panel-eyebrow">Lugares guardados</p>
          <h2 id="titulo-direcciones">Direcciones</h2>
        </div>
        <span className="chip">{direcciones.length}</span>
      </header>

      <form className="captura-rapida" onSubmit={enviarRapida}>
        <div className="captura-contenedor">
          <div className="buscador captura-campo">
            <Icono nombre="ubicacion" tamano={17} />
            <input
              ref={capturaRef}
              type="text"
              value={textoRapido}
              onChange={cambiarTextoRapido}
              placeholder="Busca un conjunto o escribe una dirección..."
              aria-label="Dirección a agregar"
              disabled={agregando}
              autoComplete="off"
              aria-autocomplete="list"
              aria-expanded={sugerencias.length > 0}
            />
          </div>
          {sugerencias.length > 0 && !conjuntoSeleccionado ? (
            <ul className="sugerencias-conjuntos" role="listbox">
              {sugerencias.map((conjunto) => (
                <li key={conjunto.id}>
                  <button
                    type="button"
                    className="sugerencia"
                    role="option"
                    aria-selected="false"
                    onClick={() => seleccionarConjunto(conjunto)}
                  >
                    <span className="sugerencia-nombre">{conjunto.nombre}</span>
                    <span className="sugerencia-meta">
                      {conjunto.etapa ? `Etapa ${conjunto.etapa}` : "Lugar · IA"}
                      {conjunto.etapa && conjunto.etapa_nombre
                        ? ` · ${conjunto.etapa_nombre}`
                        : ""}
                    </span>
                    {conjunto.referencia ? (
                      <span className="sugerencia-ref">{conjunto.referencia}</span>
                    ) : null}
                  </button>
                </li>
              ))}
            </ul>
          ) : null}
          {buscandoConjuntos && sugerencias.length === 0 ? (
            <div className="sugerencias-vacio">Buscando conjuntos...</div>
          ) : null}
        </div>
        <button
          type="submit"
          className="boton boton-primario"
          disabled={!textoRapido.trim() || accionBloqueada}
        >
          {agregando ? (
            <span className="cargador cargador-mini" />
          ) : (
            <Icono nombre="mas" tamano={16} />
          )}
          {agregando ? "Agregando" : "Agregar"}
        </button>
      </form>

      <p className="captura-ayuda">
        Busca entre los 118 conjuntos de Ciudad Verde o escribe una dirección de
        Bogotá o Soacha. Los conjuntos usan las coordenadas del Excel; si aún no
        tienen, se guardan sin ubicación hasta que se actualicen.
      </p>

      <div className="buscador">
        <Icono nombre="buscar" tamano={17} />
        <input
          type="search"
          value={busqueda}
          onChange={(evento) => setBusqueda(evento.target.value)}
          placeholder="Buscar en mis direcciones"
          aria-label="Buscar direcciones"
        />
        {busqueda ? (
          <button
            type="button"
            className="boton-icono"
            onClick={() => setBusqueda("")}
            aria-label="Limpiar búsqueda"
          >
            <Icono nombre="cerrar" tamano={14} />
          </button>
        ) : null}
      </div>

      <div className="seleccion-resumen">
        <div>
          <span className="seleccion-numero">{seleccionadas.length}</span>
          <span className="seleccion-texto">
            {seleccionadas.length === 1 ? "destino seleccionado" : "destinos seleccionados"}
          </span>
        </div>
        <button
          type="button"
          className="boton-texto"
          onClick={cargarDirecciones}
          disabled={cargandoDirecciones}
          title="Actualizar lista"
        >
          <Icono
            nombre="refrescar"
            tamano={15}
            className={cargandoDirecciones ? "girando" : ""}
          />
          Actualizar
        </button>
      </div>

      {puedeAgregarARuta && seleccionadas.length ? (
        <button
          type="button"
          className="boton boton-suave boton-ancho"
          onClick={() => agregarDestinos(seleccionadas)}
          disabled={accionBloqueada || nuevasSeleccionadas.length === 0}
        >
          <Icono nombre="mas" tamano={16} />
          {nuevasSeleccionadas.length
            ? `Agregar ${nuevasSeleccionadas.length} a la ruta`
            : "Ya están en la ruta"}
        </button>
      ) : null}

      <div className="lista-direcciones">
        {cargandoDirecciones && !direcciones.length ? (
          <div className="estado-vacio">
            <span className="cargador" />
            <p>Cargando direcciones...</p>
          </div>
        ) : null}

        {!cargandoDirecciones && !filtradas.length ? (
          <div className="estado-vacio">
            <span className="estado-vacio-icono">
              <Icono nombre="ubicacion" tamano={24} />
            </span>
            <h3>{busqueda ? "Sin coincidencias" : "Aún no hay direcciones"}</h3>
            <p>
              {busqueda
                ? "Prueba con otro nombre o dirección."
                : "Escribe tu primer destino arriba para verlo en el mapa."}
            </p>
            {!busqueda ? (
              <button
                type="button"
                className="boton boton-primario boton-compacto"
                onClick={enfocarCaptura}
              >
                <Icono nombre="mas" tamano={16} />
                Agregar dirección
              </button>
            ) : null}
          </div>
        ) : null}

        {filtradas.map((direccion) => {
          const seleccionada = seleccionadas.includes(direccion.id);
          const enRuta = idsEnRuta.has(direccion.id);
          return (
            <article
              key={direccion.id}
              className={`direccion-card ${seleccionada ? "seleccionada" : ""}`}
            >
              <label className="direccion-check">
                <input
                  type="checkbox"
                  checked={seleccionada}
                  onChange={() => alternarSeleccion(direccion.id)}
                />
                <span className="check-marca" aria-hidden="true">
                  <Icono nombre="comprobar" tamano={12} />
                </span>
              </label>

              <div className="direccion-contenido">
                <div className="direccion-titulo">
                  <strong>{direccion.nombre}</strong>
                  {enRuta ? <span className="chip chip-ruta">En ruta</span> : null}
                </div>
                <p className="direccion-texto">{direccion.direccion_original}</p>
                <p className="direccion-meta">
                  {[direccion.ciudad, direccion.departamento]
                    .filter(Boolean)
                    .join(", ") || "Sin ciudad"}
                  {direccion.latitud != null && direccion.longitud != null ? (
                    <>
                      <span className="punto-separador">·</span>
                      {Number(direccion.latitud).toFixed(5)},{" "}
                      {Number(direccion.longitud).toFixed(5)}
                    </>
                  ) : null}
                </p>
              </div>

              <div className="direccion-acciones">
                {puedeAgregarARuta && !enRuta ? (
                  <button
                    type="button"
                    className="boton-icono boton-icono-suave"
                    title="Agregar a la ruta activa"
                    onClick={() => agregarDestinos([direccion.id])}
                    disabled={accionBloqueada}
                  >
                    <Icono nombre="navegacion" tamano={15} />
                  </button>
                ) : null}
                <button
                  type="button"
                  className="boton-icono"
                  title="Editar dirección"
                  onClick={() => abrirEdicion(direccion)}
                  disabled={accionBloqueada}
                >
                  <Icono nombre="editar" tamano={15} />
                </button>
                <button
                  type="button"
                  className="boton-icono boton-peligro-suave"
                  title="Eliminar dirección"
                  onClick={() => borrar(direccion)}
                  disabled={accionBloqueada}
                >
                  <Icono nombre="basura" tamano={15} />
                </button>
              </div>
            </article>
          );
        })}
      </div>

      {direccionEditando ? (
        <AddressForm
          key={direccionEditando.id}
          direccion={direccionEditando}
          onCerrar={cerrarEdicion}
        />
      ) : null}
    </section>
  );
}
