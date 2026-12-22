import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from "react";

import { useSeguimientoUbicacion } from "../hooks/useSeguimientoUbicacion";
import {
  direccionesApi,
  recorridosApi,
  ubicacionApi,
} from "../services/api";
import { coordenadasValidas, ordenarPorVisita } from "../utils/geo";

const AppContext = createContext(null);

const ORIGEN_INICIAL = { latitud: 4.6097, longitud: -74.0817 };

function resumenRecorrido(recorrido) {
  return {
    id: recorrido.id,
    nombre: recorrido.nombre,
    estado: recorrido.estado,
    modalidad: recorrido.modalidad,
    volver_origen: recorrido.volver_origen,
    latitud_origen: recorrido.latitud_origen,
    longitud_origen: recorrido.longitud_origen,
    distancia_total: recorrido.distancia_total,
    tiempo_estimado: recorrido.tiempo_estimado,
    version: recorrido.version,
    fecha_creacion: recorrido.fecha_creacion,
    fecha_actualizacion: recorrido.fecha_actualizacion,
    fecha_finalizacion: recorrido.fecha_finalizacion,
  };
}

function destinosDesdeRuta(ruta, anteriores = []) {
  return ruta.destinos.map((destino) => ({
    ...destino,
    fecha_visita:
      anteriores.find((item) => item.direccion_id === destino.direccion_id)
        ?.fecha_visita || null,
  }));
}

function mensajeUbicacion(error) {
  if (!error) {
    return "No fue posible obtener la ubicación.";
  }
  if (error.code === 1) {
    return "Permiso de ubicación denegado. Habilítalo en el navegador.";
  }
  if (error.code === 2) {
    return "La ubicación no está disponible en este momento.";
  }
  if (error.code === 3) {
    return "La ubicación tardó demasiado en responder.";
  }
  return error.message || "No fue posible obtener la ubicación.";
}

export function AppProvider({ children }) {
  const [direcciones, setDirecciones] = useState([]);
  const [recorridos, setRecorridos] = useState([]);
  const [seleccionadas, setSeleccionadas] = useState([]);
  const [origen, setOrigen] = useState(ORIGEN_INICIAL);
  const [recorridoActivo, setRecorridoActivo] = useState(null);
  const [ruta, setRuta] = useState(null);
  const [ubicacionActual, setUbicacionActual] = useState(null);
  const [siguiendo, setSiguiendo] = useState(false);
  const [cargandoDirecciones, setCargandoDirecciones] = useState(false);
  const [cargandoRecorridos, setCargandoRecorridos] = useState(false);
  const [obteniendoUbicacion, setObteniendoUbicacion] = useState(false);
  const [ocupado, setOcupado] = useState(null);
  const [recalculando, setRecalculando] = useState(false);
  const [notificacion, setNotificacion] = useState(null);

  const recorridoRef = useRef(null);
  const rutaRef = useRef(null);
  const ubicacionActualRef = useRef(null);
  const visitaEnCursoRef = useRef(false);
  const marcarVisitadoRef = useRef(null);
  const abortRecalculoRef = useRef(null);
  const recalculandoRef = useRef(false);
  const recalculoPendienteRef = useRef(null);
  const notificacionTimerRef = useRef(null);
  const notificacionIdRef = useRef(0);
  const registrarRecalculoRef = useRef(() => {});

  ubicacionActualRef.current = ubicacionActual;

  const notificar = useCallback((tipo, mensaje, detalles = null) => {
    notificacionIdRef.current += 1;
    setNotificacion({
      id: notificacionIdRef.current,
      tipo,
      mensaje,
      detalles,
    });
    if (notificacionTimerRef.current) {
      clearTimeout(notificacionTimerRef.current);
    }
    notificacionTimerRef.current = setTimeout(
      () => setNotificacion(null),
      tipo === "error" ? 8000 : 4500,
    );
  }, []);

  const cerrarNotificacion = useCallback(() => {
    setNotificacion(null);
    if (notificacionTimerRef.current) {
      clearTimeout(notificacionTimerRef.current);
    }
  }, []);

  const guardarRecorridoActivo = useCallback((recorrido) => {
    recorridoRef.current = recorrido;
    setRecorridoActivo(recorrido);
  }, []);

  const guardarRuta = useCallback((nuevaRuta) => {
    rutaRef.current = nuevaRuta;
    setRuta(nuevaRuta);
  }, []);

  const cargarDirecciones = useCallback(async () => {
    setCargandoDirecciones(true);
    try {
      const { data } = await direccionesApi.listar({ limit: 200 });
      setDirecciones(data.items);
    } catch (error) {
      notificar("error", error.message);
    } finally {
      setCargandoDirecciones(false);
    }
  }, [notificar]);

  const cargarRecorridos = useCallback(async () => {
    setCargandoRecorridos(true);
    try {
      const { data } = await recorridosApi.listar();
      setRecorridos(data.items);
    } catch (error) {
      notificar("error", error.message);
    } finally {
      setCargandoRecorridos(false);
    }
  }, [notificar]);

  const cargarUbicacion = useCallback(async () => {
    try {
      const { data } = await ubicacionApi.actual();
      setUbicacionActual(data);
      setOrigen({ latitud: data.latitud, longitud: data.longitud });
    } catch (error) {
      if (error.status !== 404) {
        console.warn("No se pudo recuperar la última ubicación.", error);
      }
    }
  }, []);

  const obtenerPosicion = useCallback(
    () =>
      new Promise((resolve, reject) => {
        if (!navigator.geolocation) {
          reject(new Error("Este navegador no soporta geolocalización."));
          return;
        }
        navigator.geolocation.getCurrentPosition(resolve, reject, {
          enableHighAccuracy: true,
          timeout: 20000,
          maximumAge: 10000,
        });
      }),
    [],
  );

  const obtenerUbicacionEnLinea = useCallback(
    async ({ silencioso = true } = {}) => {
      try {
        const posicion = await obtenerPosicion();
        const ubicacion = {
          latitud: posicion.coords.latitude,
          longitud: posicion.coords.longitude,
          precision_metros: posicion.coords.accuracy,
        };
        setUbicacionActual(ubicacion);
        setOrigen({
          latitud: ubicacion.latitud,
          longitud: ubicacion.longitud,
        });
        return ubicacion;
      } catch (error) {
        if (!silencioso) {
          notificar("advertencia", mensajeUbicacion(error));
        }
        return null;
      }
    },
    [notificar, obtenerPosicion],
  );

  useEffect(() => {
    cargarDirecciones();
    cargarRecorridos();
  }, [cargarDirecciones, cargarRecorridos]);

  useEffect(
    () => () => {
      if (notificacionTimerRef.current) {
        clearTimeout(notificacionTimerRef.current);
      }
      if (abortRecalculoRef.current) {
        abortRecalculoRef.current.abort();
      }
    },
    [],
  );

  const aplicarRuta = useCallback((nuevaRuta) => {
    guardarRuta(nuevaRuta);
    if (["finalizado", "cancelado"].includes(nuevaRuta.estado)) {
      setSiguiendo(false);
    }
    if (
      coordenadasValidas(
        Number(nuevaRuta.latitud_origen),
        Number(nuevaRuta.longitud_origen),
      )
    ) {
      setOrigen({
        latitud: Number(nuevaRuta.latitud_origen),
        longitud: Number(nuevaRuta.longitud_origen),
      });
    }

    const anterior = recorridoRef.current;
    if (anterior && anterior.id === nuevaRuta.recorrido_id) {
      const actualizado = {
        ...anterior,
        version: nuevaRuta.version,
        estado: nuevaRuta.estado,
        modalidad: nuevaRuta.modalidad,
        volver_origen: nuevaRuta.volver_origen,
        distancia_total: nuevaRuta.distancia_total,
        tiempo_estimado: nuevaRuta.tiempo_estimado,
        latitud_origen: nuevaRuta.latitud_origen,
        longitud_origen: nuevaRuta.longitud_origen,
        destinos: destinosDesdeRuta(nuevaRuta, anterior.destinos),
        fecha_actualizacion: nuevaRuta.actualizado_en,
      };
      guardarRecorridoActivo(actualizado);
      setRecorridos((lista) =>
        lista.map((item) =>
          item.id === nuevaRuta.recorrido_id
            ? { ...item, ...resumenRecorrido(actualizado) }
            : item,
        ),
      );
    }
  }, [guardarRecorridoActivo, guardarRuta]);

  const refrescarRuta = useCallback(
    async (recorridoId) => {
      try {
        const { data } = await recorridosApi.obtenerRuta(recorridoId);
        aplicarRuta(data);
      } catch (error) {
        console.warn("No se pudo refrescar la ruta.", error);
      }
    },
    [aplicarRuta],
  );

  const ejecutarRecalculo = useCallback(
    async (ubicacion = null, { silencioso = false } = {}) => {
      const activo = recorridoRef.current;
      if (!activo) {
        return;
      }
      if (["finalizado", "cancelado"].includes(activo.estado)) {
        if (!silencioso) {
          notificar("advertencia", "El recorrido ya está cerrado.");
        }
        return;
      }

      const controlador = new AbortController();
      abortRecalculoRef.current = controlador;
      recalculandoRef.current = true;
      setRecalculando(true);

      const payload = {
        version_esperada: rutaRef.current?.version ?? activo.version,
      };
      const ubicacionEfectiva = ubicacion || ubicacionActualRef.current;
      if (ubicacionEfectiva) {
        payload.ubicacion = ubicacionEfectiva;
      }

      try {
        const { data } = await recorridosApi.recalcular(
          activo.id,
          payload,
          { signal: controlador.signal },
        );
        aplicarRuta(data);
        registrarRecalculoRef.current();
        if (data.stale) {
          notificar(
            "advertencia",
            data.advertencias?.[0] ||
              "No se pudo actualizar la ruta; se conserva la última versión.",
          );
        } else if (!silencioso) {
          notificar("exito", "Ruta recalculada correctamente.");
        }
      } catch (error) {
        if (error.cancelada) {
          return;
        }
        registrarRecalculoRef.current();
        if (error.codigo === "VERSION_DESACTUALIZADA") {
          notificar(
            "advertencia",
            "La ruta cambió desde otra acción. Se cargó la versión más reciente.",
          );
          await refrescarRuta(activo.id);
        } else {
          notificar("error", error.message);
        }
      } finally {
        if (abortRecalculoRef.current === controlador) {
          abortRecalculoRef.current = null;
          recalculandoRef.current = false;
          setRecalculando(false);
        }
        const pendiente = recalculoPendienteRef.current;
        if (pendiente && !abortRecalculoRef.current) {
          recalculoPendienteRef.current = null;
          void ejecutarRecalculo(pendiente.ubicacion, pendiente.opciones);
        }
      }
    },
    [aplicarRuta, notificar, refrescarRuta],
  );

  const recalcular = useCallback(
    (ubicacion = null, opciones = {}) => {
      if (recalculandoRef.current) {
        recalculoPendienteRef.current = {
          ubicacion: ubicacion || ubicacionActualRef.current,
          opciones: { ...opciones, silencioso: true },
        };
        return undefined;
      }
      return ejecutarRecalculo(ubicacion, opciones);
    },
    [ejecutarRecalculo],
  );

  const alPersistirUbicacion = useCallback(async (ubicacion) => {
    try {
      await ubicacionApi.actualizar(ubicacion);
    } catch (error) {
      console.warn("No se pudo guardar la ubicación.", error);
    }
  }, []);

  const alPosicion = useCallback((ubicacion) => {
    setUbicacionActual(ubicacion);
    setOrigen({
      latitud: ubicacion.latitud,
      longitud: ubicacion.longitud,
    });
  }, []);

  useEffect(() => {
    let cancelado = false;
    const iniciar = async () => {
      const ubicacion = await obtenerUbicacionEnLinea();
      if (cancelado) {
        return;
      }
      if (ubicacion) {
        await alPersistirUbicacion(ubicacion);
      } else {
        await cargarUbicacion();
      }
    };
    iniciar();
    return () => {
      cancelado = true;
    };
  }, [alPersistirUbicacion, cargarUbicacion, obtenerUbicacionEnLinea]);

  const {
    cancelarRecalculo,
    registrarRecalculo,
  } = useSeguimientoUbicacion({
    activo: true,
    siguiendo,
    recorridoId: recorridoActivo?.id ?? null,
    ruta,
    alPosicion,
    alPersistirUbicacion,
    alRecalcular: (ubicacion) => recalcular(ubicacion, { silencioso: true }),
    alLlegarDestino: (destino, ubicacion) =>
      marcarVisitadoRef.current?.(destino.direccion_id, ubicacion, {
        automatico: true,
      }),
    alError: (mensaje) => {
      notificar("error", mensaje);
      setSiguiendo(false);
    },
  });
  registrarRecalculoRef.current = registrarRecalculo;

  const cancelarRecalculoEnCurso = useCallback(() => {
    cancelarRecalculo();
    recalculoPendienteRef.current = null;
    if (abortRecalculoRef.current) {
      abortRecalculoRef.current.abort();
      abortRecalculoRef.current = null;
    }
    recalculandoRef.current = false;
    setRecalculando(false);
  }, [cancelarRecalculo]);

  const alternarSeleccion = useCallback((direccionId) => {
    setSeleccionadas((actuales) =>
      actuales.includes(direccionId)
        ? actuales.filter((id) => id !== direccionId)
        : [...actuales, direccionId],
    );
  }, []);

  const limpiarSeleccion = useCallback(() => setSeleccionadas([]), []);

  const crearDireccion = useCallback(
    async (datos) => {
      const existente = direcciones.some(
        (item) =>
          item.direccion_original.trim().toLowerCase() ===
          datos.direccion_original.trim().toLowerCase(),
      );
      const { data } = await direccionesApi.crear(datos);
      await cargarDirecciones();
      notificar(
        existente ? "info" : "exito",
        existente
          ? "Esa dirección ya estaba registrada."
          : "Dirección guardada y geocodificada.",
      );
      return data;
    },
    [cargarDirecciones, direcciones, notificar],
  );

  const actualizarDireccion = useCallback(
    async (id, datos) => {
      const anterior = direcciones.find((item) => item.id === id);
      const { data } = await direccionesApi.actualizar(id, datos);
      await cargarDirecciones();

      const activo = recorridoRef.current;
      const estaEnRuta = activo?.destinos?.some(
        (destino) =>
          destino.direccion_id === id && destino.estado_visita === "pendiente",
      );
      const cambioUbicacion =
        !anterior ||
        anterior.direccion_original !== data.direccion_original ||
        anterior.latitud !== data.latitud ||
        anterior.longitud !== data.longitud;

      if (
        estaEnRuta &&
        cambioUbicacion &&
        !["finalizado", "cancelado"].includes(activo.estado)
      ) {
        void recalcular(null, { silencioso: true });
      }

      notificar("exito", "Dirección actualizada.");
      return data;
    },
    [cargarDirecciones, direcciones, notificar, recalcular],
  );

  const eliminarDireccion = useCallback(
    async (id) => {
      try {
        await direccionesApi.eliminar(id);
        setSeleccionadas((actuales) => actuales.filter((item) => item !== id));
        await cargarDirecciones();
        notificar("exito", "Dirección eliminada.");
      } catch (error) {
        notificar("error", error.message);
      }
    },
    [cargarDirecciones, notificar],
  );

  const crearRecorrido = useCallback(
    async ({ nombre, modalidad, volverOrigen }) => {
      if (!seleccionadas.length) {
        notificar("advertencia", "Selecciona al menos una dirección.");
        return null;
      }

      setOcupado("crear");
      try {
        const ubicacionViva = await obtenerUbicacionEnLinea();
        const origenActual = ubicacionViva || origen;
        if (!coordenadasValidas(origenActual.latitud, origenActual.longitud)) {
          notificar("advertencia", "El origen no tiene coordenadas válidas.");
          return null;
        }
        const { data: recorrido } = await recorridosApi.crear({
          nombre,
          latitud_origen: origenActual.latitud,
          longitud_origen: origenActual.longitud,
          direccion_ids: seleccionadas,
          modalidad,
          volver_origen: volverOrigen,
        });

        guardarRecorridoActivo(recorrido);
        guardarRuta(null);
        setRecorridos((lista) => [
          resumenRecorrido(recorrido),
          ...lista.filter((item) => item.id !== recorrido.id),
        ]);
        setSeleccionadas([]);

        try {
          const { data } = await recorridosApi.optimizar(recorrido.id, {
            version_esperada: recorrido.version,
          });
          aplicarRuta(data);
          notificar("exito", "Recorrido creado y optimizado.");
        } catch (error) {
          notificar(
            "advertencia",
            `El recorrido se creó, pero no se pudo optimizar: ${error.message}`,
          );
          await refrescarRuta(recorrido.id);
        }

        await cargarRecorridos();
        return recorrido;
      } catch (error) {
        notificar("error", error.message);
        return null;
      } finally {
        setOcupado(null);
      }
    },
    [
      aplicarRuta,
      cargarRecorridos,
      guardarRecorridoActivo,
      guardarRuta,
      notificar,
      obtenerUbicacionEnLinea,
      origen,
      refrescarRuta,
      seleccionadas,
    ],
  );

  const abrirRecorrido = useCallback(
    async (id) => {
      setOcupado(`abrir-${id}`);
      try {
        const [respuestaRuta, respuestaRecorrido] = await Promise.all([
          recorridosApi.obtenerRuta(id),
          recorridosApi.obtener(id),
        ]);
        const nuevaRuta = respuestaRuta.data;
        const recorrido = respuestaRecorrido.data;
        guardarRecorridoActivo(recorrido);
        guardarRuta(nuevaRuta);
        setSeleccionadas([]);
        setSiguiendo(false);
        setOrigen({
          latitud: nuevaRuta.latitud_origen,
          longitud: nuevaRuta.longitud_origen,
        });
      } catch (error) {
        notificar("error", error.message);
      } finally {
        setOcupado(null);
      }
    },
    [guardarRecorridoActivo, guardarRuta, notificar],
  );

  const cerrarRecorrido = useCallback(() => {
    cancelarRecalculoEnCurso();
    setSiguiendo(false);
    guardarRecorridoActivo(null);
    guardarRuta(null);
    setSeleccionadas([]);
    cargarRecorridos();
  }, [
    cancelarRecalculoEnCurso,
    cargarRecorridos,
    guardarRecorridoActivo,
    guardarRuta,
  ]);

  const limpiarDirecciones = useCallback(async () => {
    setOcupado("limpiar-direcciones");
    try {
      await direccionesApi.limpiar();
      await cargarDirecciones();
      cerrarRecorrido();
      notificar("exito", "Todas las direcciones fueron eliminadas.");
    } catch (error) {
      notificar("error", error.message);
    } finally {
      setOcupado(null);
    }
  }, [cargarDirecciones, cerrarRecorrido, notificar]);

  const eliminarRecorrido = useCallback(
    async (id) => {
      setOcupado(`eliminar-${id}`);
      try {
        await recorridosApi.eliminar(id);
        if (recorridoRef.current?.id === id) {
          cerrarRecorrido();
        }
        await cargarRecorridos();
        notificar("exito", "Recorrido eliminado.");
      } catch (error) {
        notificar("error", error.message);
      } finally {
        setOcupado(null);
      }
    },
    [cargarRecorridos, cerrarRecorrido, notificar],
  );

  const cambiarEstado = useCallback(
    async (estado) => {
      const activo = recorridoRef.current;
      if (!activo) {
        return;
      }
      cancelarRecalculoEnCurso();
      setOcupado(`estado-${estado}`);
      try {
        const { data: recorrido } = await recorridosApi.actualizar(activo.id, {
          estado,
        });
        guardarRecorridoActivo(recorrido);
        if (rutaRef.current) {
          guardarRuta({ ...rutaRef.current, estado: recorrido.estado });
        }
        setRecorridos((lista) =>
          lista.map((item) =>
            item.id === recorrido.id
              ? { ...item, ...resumenRecorrido(recorrido) }
              : item,
          ),
        );

        if (estado === "en_curso") {
          setSiguiendo(true);
          notificar("exito", "Seguimiento iniciado.");
        } else if (estado === "pausado") {
          setSiguiendo(false);
          notificar("info", "Seguimiento pausado.");
        } else if (estado === "finalizado") {
          setSiguiendo(false);
          notificar("exito", "Recorrido finalizado.");
          await cargarRecorridos();
        }
      } catch (error) {
        notificar("error", error.message);
      } finally {
        setOcupado(null);
      }
    },
    [
      cancelarRecalculoEnCurso,
      cargarRecorridos,
      guardarRecorridoActivo,
      guardarRuta,
      notificar,
    ],
  );

  const agregarDestinos = useCallback(
    async (ids) => {
      const activo = recorridoRef.current;
      if (!activo) {
        return;
      }
      const existentes = new Set(
        (recorridoRef.current.destinos || []).map(
          (destino) => destino.direccion_id,
        ),
      );
      const nuevos = ids.filter((id) => !existentes.has(id));
      if (!nuevos.length) {
        notificar("info", "Las direcciones seleccionadas ya están en la ruta.");
        return;
      }

      cancelarRecalculoEnCurso();
      setOcupado("agregar");
      try {
        let ultimaRuta = rutaRef.current;
        for (const direccionId of nuevos) {
          const payload = {
            direccion_id: direccionId,
            version_esperada: ultimaRuta?.version,
          };
          if (ubicacionActual) {
            payload.ubicacion = ubicacionActual;
          }
          const { data } = await recorridosApi.agregarDestino(
            activo.id,
            payload,
          );
          aplicarRuta(data);
          ultimaRuta = data;
        }
        setSeleccionadas([]);
        notificar(
          "exito",
          nuevos.length === 1
            ? "Destino agregado y ruta optimizada."
            : `${nuevos.length} destinos agregados y ruta optimizada.`,
        );
      } catch (error) {
        if (error.codigo === "VERSION_DESACTUALIZADA") {
          await refrescarRuta(activo.id);
        }
        notificar("error", error.message);
      } finally {
        setOcupado(null);
      }
    },
    [
      aplicarRuta,
      cancelarRecalculoEnCurso,
      notificar,
      refrescarRuta,
      ubicacionActual,
    ],
  );

  const agregarDireccionRapida = useCallback(
    async (entrada) => {
      const datos = typeof entrada === "string" ? { texto: entrada } : entrada || {};
      const direccionTexto = String(datos.texto || "").trim();
      if (!direccionTexto) {
        notificar("advertencia", "Escribe una dirección.");
        return null;
      }

      const tieneLatitud =
        datos.latitud !== null &&
        datos.latitud !== undefined &&
        datos.latitud !== "";
      const tieneLongitud =
        datos.longitud !== null &&
        datos.longitud !== undefined &&
        datos.longitud !== "";
      const latitud = tieneLatitud ? Number(datos.latitud) : Number.NaN;
      const longitud = tieneLongitud ? Number(datos.longitud) : Number.NaN;
      const usaCoordenadas =
        tieneLatitud &&
        tieneLongitud &&
        coordenadasValidas(latitud, longitud);

      const payload = {
        nombre: String(datos.nombre || direccionTexto).slice(0, 150),
        direccion_original: direccionTexto.slice(0, 500),
        pais: datos.pais || "Colombia",
      };
      if (datos.ciudad) {
        payload.ciudad = String(datos.ciudad).slice(0, 120);
      }
      if (datos.departamento) {
        payload.departamento = String(datos.departamento).slice(0, 120);
      }
      if (usaCoordenadas) {
        payload.latitud = latitud;
        payload.longitud = longitud;
      }

      setOcupado("agregar-direccion");
      try {
        const { data } = await direccionesApi.crear(payload);
        await cargarDirecciones();


        const tieneCoordenadas = coordenadasValidas(
          Number(data.latitud),
          Number(data.longitud),
        );
        const sinCoordenadasCatalogo =
          data.proveedor_geocodificacion === "catalogo_sin_coordenadas";
        const activo = recorridoRef.current;
        const rutaAbierta =
          activo && !["finalizado", "cancelado"].includes(activo.estado);

        if (rutaAbierta) {
          if (!tieneCoordenadas) {
            notificar(
              "advertencia",
              sinCoordenadasCatalogo
                ? "El conjunto se guardó, pero aún no tiene coordenadas en el Excel; no se agregó a la ruta."
                : "La dirección se guardó, pero no se pudo geocodificar; no se agregó a la ruta.",
            );
            return data;
          }
          await agregarDestinos([data.id]);
          return data;
        }

        const candidatas = [...direcciones, data]
          .filter(
            (item, indice, lista) =>
              lista.findIndex((otro) => otro.id === item.id) === indice,
          )
          .filter((item) =>
            coordenadasValidas(Number(item.latitud), Number(item.longitud)),
          );

        if (!candidatas.length) {
          notificar(
            "advertencia",
            sinCoordenadasCatalogo
              ? "El conjunto se guardó, pero aún no tiene coordenadas en el Excel."
              : "La dirección se guardó, pero no se pudo geocodificar.",
          );
          return data;
        }

        const nombre = `Ruta ${new Intl.DateTimeFormat("es-CO", {
          day: "2-digit",
          month: "short",
          hour: "2-digit",
          minute: "2-digit",
        }).format(new Date())}`;
        const ubicacionViva = await obtenerUbicacionEnLinea();
        const origenActual = ubicacionViva || origen;

        const { data: recorrido } = await recorridosApi.crear({
          nombre,
          latitud_origen: origenActual.latitud,
          longitud_origen: origenActual.longitud,
          direccion_ids: candidatas.map((item) => item.id),
          modalidad: "distancia",
          volver_origen: false,
        });

        guardarRecorridoActivo(recorrido);
        guardarRuta(null);
        setRecorridos((lista) => [
          resumenRecorrido(recorrido),
          ...lista.filter((item) => item.id !== recorrido.id),
        ]);
        setSeleccionadas([]);

        try {
          const { data: rutaOptimizada } = await recorridosApi.optimizar(
            recorrido.id,
            { version_esperada: recorrido.version },
          );
          aplicarRuta(rutaOptimizada);
          notificar(
            "exito",
            "Dirección agregada y ruta reorganizada por distancia.",
          );
        } catch (error) {
          notificar(
            "advertencia",
            `La dirección se guardó, pero no se pudo optimizar: ${error.message}`,
          );
          await refrescarRuta(recorrido.id);
        }

        await cargarRecorridos();
        return data;
      } catch (error) {
        notificar("error", error.message);
        return null;
      } finally {
        setOcupado(null);
      }
    },
    [
      agregarDestinos,
      aplicarRuta,
      cargarDirecciones,
      cargarRecorridos,
      direcciones,
      guardarRecorridoActivo,
      guardarRuta,
      notificar,
      obtenerUbicacionEnLinea,
      origen,
      refrescarRuta,
    ],
  );

  const marcarVisitado = useCallback(
    async (direccionId, ubicacionOverride = null, { automatico = false } = {}) => {
      const activo = recorridoRef.current;
      if (!activo || visitaEnCursoRef.current) {
        return false;
      }
      visitaEnCursoRef.current = true;
      cancelarRecalculoEnCurso();
      setOcupado("visitar");
      try {
        const destino = [
          ...(rutaRef.current?.destinos || []),
          ...(activo.destinos || []),
        ].find((item) => item.direccion_id === direccionId);
        const tieneCoordenadas =
          destino &&
          destino.latitud !== null &&
          destino.latitud !== undefined &&
          destino.longitud !== null &&
          destino.longitud !== undefined &&
          coordenadasValidas(Number(destino.latitud), Number(destino.longitud));
        const ubicacionDestino = tieneCoordenadas
          ? {
              latitud: Number(destino.latitud),
              longitud: Number(destino.longitud),
              precision_metros: null,
              recorrido_id: activo.id,
            }
          : null;
        const ubicacionBase =
          ubicacionOverride ||
          (siguiendo ? ubicacionActualRef.current : null) ||
          ubicacionDestino;
        const ubicacion = ubicacionBase
          ? { ...ubicacionBase, recorrido_id: activo.id }
          : null;
        const payload = {
          direccion_id: direccionId,
          version_esperada: rutaRef.current?.version,
        };
        if (ubicacion) {
          payload.ubicacion = ubicacion;
        }
        const { data } = await recorridosApi.marcarVisitado(
          activo.id,
          payload,
        );
        aplicarRuta(data);
        if (ubicacion) {
          setUbicacionActual(ubicacion);
          await alPersistirUbicacion(ubicacion);
        }
        notificar(
          "exito",
          automatico
            ? `Llegaste a ${destino?.nombre || "destino"}. Ruta actualizada.`
            : "Destino marcado como visitado.",
        );
        return true;
      } catch (error) {
        if (error.codigo === "VERSION_DESACTUALIZADA") {
          await refrescarRuta(activo.id);
        }
        notificar("error", error.message);
        return false;
      } finally {
        visitaEnCursoRef.current = false;
        setOcupado(null);
      }
    },
    [
      alPersistirUbicacion,
      aplicarRuta,
      cancelarRecalculoEnCurso,
      notificar,
      refrescarRuta,
      siguiendo,
    ],
  );
  marcarVisitadoRef.current = marcarVisitado;

  const eliminarDestino = useCallback(
    async (direccionId) => {
      const activo = recorridoRef.current;
      if (!activo) {
        return;
      }
      cancelarRecalculoEnCurso();
      setOcupado("eliminar-destino");
      try {
        const payload = {
          version_esperada: rutaRef.current?.version,
        };
        if (ubicacionActual) {
          payload.ubicacion = ubicacionActual;
        }
        const { data } = await recorridosApi.eliminarDestino(
          activo.id,
          direccionId,
          payload,
        );
        aplicarRuta(data);
        notificar("exito", "Destino eliminado de la ruta.");
      } catch (error) {
        if (error.codigo === "VERSION_DESACTUALIZADA") {
          await refrescarRuta(activo.id);
        }
        notificar("error", error.message);
      } finally {
        setOcupado(null);
      }
    },
    [aplicarRuta, cancelarRecalculoEnCurso, notificar, refrescarRuta, ubicacionActual],
  );

  const usarMiUbicacion = useCallback(async () => {
    setObteniendoUbicacion(true);
    try {
      const posicion = await obtenerPosicion();
      const ubicacion = {
        latitud: posicion.coords.latitude,
        longitud: posicion.coords.longitude,
        precision_metros: posicion.coords.accuracy,
      };
      setUbicacionActual(ubicacion);
      setOrigen({
        latitud: ubicacion.latitud,
        longitud: ubicacion.longitud,
      });

      const activo = recorridoRef.current;
      if (activo) {
        await alPersistirUbicacion({
          ...ubicacion,
          recorrido_id: activo.id,
        });
        if (!["finalizado", "cancelado"].includes(activo.estado)) {
          await recalcular(
            { ...ubicacion, recorrido_id: activo.id },
            { silencioso: false },
          );
        }
      } else {
        await alPersistirUbicacion(ubicacion);
        notificar("exito", "Origen actualizado con tu ubicación.");
      }
    } catch (error) {
      notificar("advertencia", mensajeUbicacion(error));
    } finally {
      setObteniendoUbicacion(false);
    }
  }, [
    alPersistirUbicacion,
    notificar,
    obtenerPosicion,
    recalcular,
  ]);

  const cambiarOrigen = useCallback((latitud, longitud) => {
    if (coordenadasValidas(latitud, longitud)) {
      setOrigen({ latitud, longitud });
    }
  }, []);

  const idsEnRuta = new Set(
    (recorridoActivo?.destinos || ruta?.destinos || []).map(
      (destino) => destino.direccion_id,
    ),
  );
  const destinosPendientes = ordenarPorVisita(
    (ruta?.destinos || []).filter(
      (destino) => destino.estado_visita === "pendiente",
    ),
  );
  const destinosVisitados = ordenarPorVisita(
    (ruta?.destinos || []).filter(
      (destino) => destino.estado_visita === "visitado",
    ),
  );

  const valor = {
    direcciones,
    recorridos,
    seleccionadas,
    origen,
    recorridoActivo,
    ruta,
    ubicacionActual,
    siguiendo,
    cargandoDirecciones,
    cargandoRecorridos,
    obteniendoUbicacion,
    ocupado,
    recalculando,
    notificacion,
    idsEnRuta,
    destinosPendientes,
    destinosVisitados,
    cargarDirecciones,
    cargarRecorridos,
    alternarSeleccion,
    limpiarSeleccion,
    crearDireccion,
    actualizarDireccion,
    eliminarDireccion,
    limpiarDirecciones,
    crearRecorrido,
    abrirRecorrido,
    cerrarRecorrido,
    eliminarRecorrido,
    cambiarEstado,
    recalcular,
    agregarDestinos,
    agregarDireccionRapida,
    marcarVisitado,
    eliminarDestino,
    usarMiUbicacion,
    cambiarOrigen,
    notificar,
    cerrarNotificacion,
  };

  return <AppContext.Provider value={valor}>{children}</AppContext.Provider>;
}

export function useApp() {
  const contexto = useContext(AppContext);
  if (!contexto) {
    throw new Error("useApp debe usarse dentro de AppProvider.");
  }
  return contexto;
}
