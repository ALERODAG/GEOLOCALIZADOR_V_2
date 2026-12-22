import { useRef, useState } from "react";

import { useApp } from "../context/AppContext";
import { coordenadasValidas } from "../utils/geo";
import { Modal } from "./Modal";

const CAMPOS_INICIALES = {
  nombre: "",
  direccion_original: "",
  ciudad: "",
  departamento: "",
  pais: "Colombia",
  latitud: "",
  longitud: "",
  observaciones: "",
};

function desdeDireccion(direccion) {
  if (!direccion) {
    return CAMPOS_INICIALES;
  }
  return {
    nombre: direccion.nombre || "",
    direccion_original: direccion.direccion_original || "",
    ciudad: direccion.ciudad || "",
    departamento: direccion.departamento || "",
    pais: direccion.pais || "",
    latitud: direccion.latitud != null ? String(direccion.latitud) : "",
    longitud: direccion.longitud != null ? String(direccion.longitud) : "",
    observaciones: direccion.observaciones || "",
  };
}

function valorNormalizado(valor) {
  const texto = String(valor ?? "").trim();
  if (texto === "") {
    return "";
  }
  const numero = Number(texto);
  return Number.isFinite(numero) ? String(numero) : texto;
}

export function AddressForm({ direccion, onCerrar }) {
  const { crearDireccion, actualizarDireccion } = useApp();
  const [formulario, setFormulario] = useState(() => desdeDireccion(direccion));
  const [error, setError] = useState("");
  const [guardando, setGuardando] = useState(false);
  const inicialRef = useRef(desdeDireccion(direccion));

  const editando = Boolean(direccion);

  const cambiar = (evento) => {
    const { name, value } = evento.target;
    setFormulario((actual) => ({ ...actual, [name]: value }));
    if (error) {
      setError("");
    }
  };

  const enviar = async (evento) => {
    evento.preventDefault();
    const nombre = formulario.nombre.trim();
    const direccionOriginal = formulario.direccion_original.trim();

    if (!nombre) {
      setError("El nombre es obligatorio.");
      return;
    }
    if (direccionOriginal.length < 3) {
      setError("La dirección debe tener al menos 3 caracteres.");
      return;
    }

    const latitudTexto = formulario.latitud.trim();
    const longitudTexto = formulario.longitud.trim();
    const tieneLatitud = latitudTexto !== "";
    const tieneLongitud = longitudTexto !== "";

    if (tieneLatitud !== tieneLongitud) {
      setError("Latitud y longitud deben completarse juntas.");
      return;
    }

    let latitud = null;
    let longitud = null;
    if (tieneLatitud && tieneLongitud) {
      latitud = Number(latitudTexto);
      longitud = Number(longitudTexto);
      if (!coordenadasValidas(latitud, longitud)) {
        setError("Las coordenadas no son válidas.");
        return;
      }
    }

    const datos = {
      nombre,
      direccion_original: direccionOriginal,
      ciudad: formulario.ciudad.trim() || null,
      departamento: formulario.departamento.trim() || null,
      pais: formulario.pais.trim() || null,
      observaciones: formulario.observaciones.trim() || null,
    };

    const coordenadasCambiaron =
      valorNormalizado(latitudTexto) !==
        valorNormalizado(inicialRef.current.latitud) ||
      valorNormalizado(longitudTexto) !==
        valorNormalizado(inicialRef.current.longitud);

    if (!editando || (tieneLatitud && coordenadasCambiaron)) {
      if (tieneLatitud) {
        datos.latitud = latitud;
        datos.longitud = longitud;
      }
    }

    setGuardando(true);
    try {
      if (editando) {
        await actualizarDireccion(direccion.id, datos);
      } else {
        await crearDireccion(datos);
      }
      onCerrar();
    } catch (fallo) {
      setError(fallo.message);
    } finally {
      setGuardando(false);
    }
  };

  return (
    <Modal
      titulo={editando ? "Editar dirección" : "Nueva dirección"}
      descripcion="Si no ingresas coordenadas, se geocodificará automáticamente con Nominatim."
      onCerrar={onCerrar}
      ancho="ancho"
    >
      <form className="formulario" onSubmit={enviar}>
        <div className="campo">
          <label htmlFor="nombre">Nombre del lugar</label>
          <input
            id="nombre"
            name="nombre"
            value={formulario.nombre}
            onChange={cambiar}
            placeholder="Casa, oficina, cliente..."
            maxLength={150}
            autoFocus
          />
        </div>

        <div className="campo">
          <label htmlFor="direccion_original">Dirección</label>
          <input
            id="direccion_original"
            name="direccion_original"
            value={formulario.direccion_original}
            onChange={cambiar}
            placeholder="Calle 10 # 20-30"
            maxLength={500}
          />
        </div>

        <div className="formulario-grilla">
          <div className="campo">
            <label htmlFor="ciudad">Ciudad</label>
            <input
              id="ciudad"
              name="ciudad"
              value={formulario.ciudad}
              onChange={cambiar}
              placeholder="Bogotá"
              maxLength={120}
            />
          </div>
          <div className="campo">
            <label htmlFor="departamento">Departamento</label>
            <input
              id="departamento"
              name="departamento"
              value={formulario.departamento}
              onChange={cambiar}
              placeholder="Cundinamarca"
              maxLength={120}
            />
          </div>
        </div>

        <div className="formulario-grilla">
          <div className="campo">
            <label htmlFor="pais">País</label>
            <input
              id="pais"
              name="pais"
              value={formulario.pais}
              onChange={cambiar}
              placeholder="Colombia"
              maxLength={80}
            />
          </div>
          <div className="campo">
            <label htmlFor="observaciones">Observaciones</label>
            <input
              id="observaciones"
              name="observaciones"
              value={formulario.observaciones}
              onChange={cambiar}
              placeholder="Torre, apartamento, referencia..."
            />
          </div>
        </div>

        <div className="campo">
          <label>
            Coordenadas manuales <span className="etiqueta-opcional">opcional</span>
          </label>
          <div className="formulario-grilla">
            <input
              aria-label="Latitud"
              name="latitud"
              value={formulario.latitud}
              onChange={cambiar}
              placeholder="Latitud, ej. 4.6097"
              inputMode="decimal"
            />
            <input
              aria-label="Longitud"
              name="longitud"
              value={formulario.longitud}
              onChange={cambiar}
              placeholder="Longitud, ej. -74.0817"
              inputMode="decimal"
            />
          </div>
          {editando ? (
            <p className="campo-ayuda">
              Si cambias la dirección y dejas las coordenadas intactas, se
              geocodificará de nuevo.
            </p>
          ) : null}
        </div>

        {error ? (
          <div className="formulario-error" role="alert">
            {error}
          </div>
        ) : null}

        <div className="formulario-acciones">
          <button type="button" className="boton boton-secundario" onClick={onCerrar}>
            Cancelar
          </button>
          <button type="submit" className="boton boton-primario" disabled={guardando}>
            {guardando ? "Guardando..." : editando ? "Guardar cambios" : "Guardar dirección"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
