import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { useApp } from "../context/AppContext";
import { useBusquedaPorVoz } from "../hooks/useBusquedaPorVoz";
import { conjuntosApi } from "../services/api";
import {
  coordenadasValidas,
  formatearDuracion,
  haversineMetros,
} from "../utils/geo";
import { Icono } from "./Icono";

const normalizarTexto = (texto) =>
  String(texto || "")
    .normalize("NFD")
    .replace(/\p{Diacritic}/gu, "")
    .toLowerCase();

function textoConjunto(conjunto) {
  if (!conjunto.etapa) {
    return conjunto.referencia || conjunto.nombre;
  }
  return `Conjunto ${conjunto.nombre}, Ciudad Verde, Soacha, Cundinamarca`;
}

export function DestinosPanel() {
  const {
    direcciones,
    seleccionadas,
    origen,
    ubicacionActual,
    ruta,
    idsEnRuta,
    alternarSeleccion,
    eliminarDireccion,
    limpiarDirecciones,
    eliminarDestino,
    agregarDireccionRapida,
    notificar,
  } = useApp();

  const [texto, setTexto] = useState("");
  const [sugerencias, setSugerencias] = useState([]);
  const [conjuntoSeleccionado, setConjuntoSeleccionado] = useState(null);
  const entradaRef = useRef(null);
  const baseVozRef = useRef("");

  const unirConBase = useCallback((fragmento) => {
    const base = baseVozRef.current.trim();
    return base ? `${base} ${fragmento}` : fragmento;
  }, []);

  const alIniciar = useCallback(() => {
    baseVozRef.current = texto.trim();
  }, [texto]);

  const alParcial = useCallback(
    (parcial) => {
      setConjuntoSeleccionado(null);
      setTexto(unirConBase(parcial));
    },
    [unirConBase],
  );

  const alTranscribir = useCallback(
    (transcripcion) => {
      setConjuntoSeleccionado(null);
      setTexto(unirConBase(transcripcion));
      entradaRef.current?.focus();
      notificar("info", `Escuchado: ${transcripcion}`);
    },
    [notificar, unirConBase],
  );

  const alCancelar = useCallback(() => {
    setTexto(baseVozRef.current);
  }, []);

  useEffect(() => {
    const termino = texto.trim();
    if (conjuntoSeleccionado || termino.length < 2) {
      setSugerencias([]);
      return undefined;
    }

    const controlador = new AbortController();
    const temporizador = setTimeout(async () => {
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
      }
    }, 250);

    return () => {
      clearTimeout(temporizador);
      controlador.abort();
    };
  }, [texto, conjuntoSeleccionado]);

  const referencia = ubicacionActual || origen;

  const destinos = useMemo(() => {
    const latitud = Number(referencia?.latitud);
    const longitud = Number(referencia?.longitud);
    if (!coordenadasValidas(latitud, longitud)) {
      return [];
    }
    return direcciones
      .filter((direccion) =>
        coordenadasValidas(direccion.latitud, direccion.longitud),
      )
      .map((direccion) => ({
        ...direccion,
        distancia_metros: haversineMetros(
          [latitud, longitud],
          [Number(direccion.latitud), Number(direccion.longitud)],
        ),
      }))
      .sort((a, b) => a.distancia_metros - b.distancia_metros);
  }, [direcciones, referencia?.latitud, referencia?.longitud]);

  const distanciaTotal = Number.isFinite(Number(ruta?.distancia_total))
    ? Number(ruta.distancia_total)
    : destinos.reduce((total, destino) => total + destino.distancia_metros, 0);
  const tiempoTotal = Number.isFinite(Number(ruta?.tiempo_estimado))
    ? Number(ruta.tiempo_estimado)
    : distanciaTotal / 3.33;

  const elegirSugerencia = (conjunto) => {
    setConjuntoSeleccionado(conjunto);
    setTexto(textoConjunto(conjunto));
    setSugerencias([]);
    entradaRef.current?.focus();
  };

  const guardarDestino = useCallback(
    async (termino, conjunto, restaurar = "") => {
      const creada = await agregarDireccionRapida(
        conjunto
          ? {
              texto: textoConjunto(conjunto),
              nombre: conjunto.etapa
                ? `Conjunto ${conjunto.nombre}`
                : conjunto.nombre,
              ...(conjunto.etapa
                ? { ciudad: "Soacha", departamento: "Cundinamarca" }
                : {}),
              latitud: conjunto.latitud,
              longitud: conjunto.longitud,
            }
          : termino,
      );

      if (creada) {
        setTexto(restaurar);
        setConjuntoSeleccionado(null);
        entradaRef.current?.focus();
      }
      return creada;
    },
    [agregarDireccionRapida],
  );

  const agregar = async (evento) => {
    evento.preventDefault();
    const termino = texto.trim();
    if (!termino) {
      return;
    }

    const normalizado = normalizarTexto(termino);
    const conjunto =
      conjuntoSeleccionado ||
      sugerencias.find(
        (item) => normalizarTexto(item.nombre) === normalizado,
      ) ||
      (sugerencias.length === 1 ? sugerencias[0] : null);

    await guardarDestino(termino, conjunto);
  };

  const alCommit = useCallback((transcripcion) => {
    const termino = transcripcion.replace(/\s+/g, " ").trim();
    if (!termino) {
      return;
    }
    const base = baseVozRef.current;
    setConjuntoSeleccionado(null);
    setTexto(base ? `${base} ${termino}` : termino);
    entradaRef.current?.focus();
  }, []);

  const { escuchando, soportado, iniciar, detener } = useBusquedaPorVoz({
    alIniciar,
    alParcial,
    alTranscribir,
    alCommit,
    alCancelar,
    alError: (mensaje, codigo) =>
      notificar("advertencia", codigo ? `${mensaje} (${codigo})` : mensaje),
  });

  const quitar = async (destino) => {
    if (idsEnRuta.has(destino.id)) {
      await eliminarDestino(destino.id);
    }
    await eliminarDireccion(destino.id);
  };

  return (
    <section className="panel panel-destinos" aria-label="Destinos por distancia">
      <form className="destinos-buscar" onSubmit={agregar}>
        <div className="destinos-campo">
          <input
            ref={entradaRef}
            type="text"
            value={texto}
            onChange={(evento) => {
              setConjuntoSeleccionado(null);
              setTexto(evento.target.value);
            }}
            placeholder="Escribe el nombre del conjunto..."
            aria-label="Nombre del conjunto o dirección"
            autoComplete="off"
          />
          {sugerencias.length > 0 && !conjuntoSeleccionado ? (
            <ul className="sugerencias-conjuntos" role="listbox">
              {sugerencias.map((conjunto) => (
                <li key={conjunto.id}>
                  <button
                    type="button"
                    className="sugerencia"
                    role="option"
                    aria-selected="false"
                    onClick={() => elegirSugerencia(conjunto)}
                  >
                    <span className="sugerencia-nombre">{conjunto.nombre}</span>
                    <span className="sugerencia-meta">
                      {conjunto.etapa
                        ? conjunto.origen === "gemini"
                          ? `IA · Etapa ${conjunto.etapa}`
                          : `Etapa ${conjunto.etapa}`
                        : "Lugar · IA"}
                      {conjunto.etapa && conjunto.etapa_nombre
                        ? ` · ${conjunto.etapa_nombre}`
                        : ""}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          ) : null}
        </div>
        <button
          type="button"
          className={`destinos-voz ${escuchando ? "escuchando" : ""}`}
          onMouseDown={(evento) => {
            if (evento.button !== 0) {
              return;
            }
            evento.preventDefault();
            iniciar();
          }}
          onMouseUp={detener}
          onMouseLeave={() => {
            if (escuchando) {
              detener();
            }
          }}
          onTouchStart={(evento) => {
            evento.preventDefault();
            iniciar();
          }}
          onTouchEnd={(evento) => {
            evento.preventDefault();
            detener();
          }}
          onClick={(evento) => {
            if (evento.detail === 0) {
              if (escuchando) {
                detener();
              } else {
                iniciar();
              }
            }
          }}
          aria-pressed={escuchando}
          aria-label={
            !soportado
              ? "Búsqueda por voz no disponible en este navegador"
              : escuchando
                ? "Suelta para agregar el conjunto"
                : "Mantén presionado para buscar por voz"
          }
          title={
            !soportado
              ? "Búsqueda por voz no disponible en este navegador"
              : escuchando
                ? "Suelta para agregar el conjunto"
                : "Mantén presionado para buscar por voz"
          }
        >
          <Icono nombre="microfono" tamano={18} />
        </button>
        <button
          type="submit"
          className="destinos-agregar"
          disabled={!texto.trim()}
          aria-label="Agregar destino"
          title="Agregar destino"
        >
          <Icono nombre="mas" tamano={20} />
        </button>
      </form>

      {!soportado ? (
        <p className="destinos-voz-aviso" role="status">
          Búsqueda por voz no disponible. Usa Chrome, Edge o Safari y abre la
          app en localhost o HTTPS.
        </p>
      ) : null}

      <div className="destinos-utilidades">
        <button
          type="button"
          className="boton-texto"
          onClick={limpiarDirecciones}
          disabled={!direcciones.length}
        >
          <Icono nombre="basura" tamano={15} />
          Limpiar todas
        </button>
      </div>

      <div className="resumen-distancia">
        <Icono nombre="ubicacion" tamano={16} />
        <strong>{(distanciaTotal / 1000).toFixed(1)} km</strong>
        <span className="punto-separador">·</span>
        <span>~{formatearDuracion(tiempoTotal)}</span>
      </div>

      <div className="destinos-lista">
        {destinos.map((destino, indice) => {
          const seleccionado = seleccionadas.includes(destino.id);
          return (
            <article
              key={destino.id}
              className={`destino-fila ${seleccionado ? "seleccionado" : ""}`}
            >
              <span className="destino-orden">
                {seleccionado ? (
                  <Icono nombre="comprobar" tamano={14} />
                ) : (
                  indice + 1
                )}
              </span>
              <div className="destino-info">
                <strong>{destino.nombre}</strong>
                <span className="destino-distancia">
                  {(destino.distancia_metros / 1000).toFixed(1)} km
                </span>
              </div>
              <div className="destino-acciones">
                {!seleccionado ? (
                  <button
                    type="button"
                    className="boton-icono destino-confirmar"
                    title="Seleccionar destino"
                    aria-label={`Seleccionar ${destino.nombre}`}
                    onClick={() => alternarSeleccion(destino.id)}
                  >
                    <Icono nombre="comprobar" tamano={15} />
                  </button>
                ) : null}
                <button
                  type="button"
                  className="boton-icono boton-peligro-suave"
                  title="Quitar destino"
                  aria-label={`Quitar ${destino.nombre}`}
                  onClick={() => quitar(destino)}
                >
                  <Icono nombre="cerrar" tamano={14} />
                </button>
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}
