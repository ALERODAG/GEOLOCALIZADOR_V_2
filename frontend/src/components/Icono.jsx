const TRAZOS = {
  buscar: <path d="m21 21-4.35-4.35M19 11a8 8 0 1 1-16 0 8 8 0 0 1 16 0Z" />,
  microfono: (
    <>
      <rect x="9" y="2" width="6" height="12" rx="3" />
      <path d="M5 10a7 7 0 0 0 14 0M12 17v5M8 22h8" />
    </>
  ),
  mas: <path d="M12 5v14M5 12h14" />,
  editar: (
    <>
      <path d="M12 20h9" />
      <path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z" />
    </>
  ),
  basura: (
    <>
      <path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6" />
      <path d="M10 11v5M14 11v5" />
    </>
  ),
  ubicacion: (
    <>
      <path d="M20 10c0 5-8 11-8 11S4 15 4 10a8 8 0 1 1 16 0Z" />
      <circle cx="12" cy="10" r="2.5" />
    </>
  ),
  navegacion: <path d="m3 11 19-9-9 19-2-8Z" />,
  reloj: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3 2" />
    </>
  ),
  ruta: (
    <>
      <circle cx="6" cy="19" r="2" />
      <circle cx="18" cy="5" r="2" />
      <path d="M8 19h6a4 4 0 0 0 0-8H9a4 4 0 0 1 0-8h5" />
    </>
  ),
  reproducir: <path d="m8 5 11 7-11 7Z" />,
  pausa: (
    <>
      <path d="M9 5v14M15 5v14" />
    </>
  ),
  finalizar: (
    <>
      <path d="M5 12h14M13 6l6 6-6 6" />
    </>
  ),
  comprobar: <path d="m5 12 4 4L19 6" />,
  cerrar: <path d="M6 6l12 12M18 6 6 18" />,
  refrescar: (
    <>
      <path d="M20 7v5h-5" />
      <path d="M4 17v-5h5" />
      <path d="M6.1 9A7 7 0 0 1 18.7 7L20 12M4 12l1.3 5A7 7 0 0 0 17.9 15" />
    </>
  ),
  rayo: <path d="M13 2 4 14h7l-1 8 9-12h-7Z" />,
  capas: (
    <>
      <path d="m12 3 9 5-9 5-9-5Z" />
      <path d="m3 13 9 5 9-5" />
    </>
  ),
  info: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 11v5M12 8h.01" />
    </>
  ),
  alerta: (
    <>
      <path d="M10.3 4.2 2.6 18a1.4 1.4 0 0 0 1.3 2h16.2a1.4 1.4 0 0 0 1.3-2L13.7 4.2a1.8 1.8 0 0 0-3.4 0Z" />
      <path d="M12 9v4M12 17h.01" />
    </>
  ),
  chevron: <path d="m9 18 6-6-6-6" />,
  historial: (
    <>
      <path d="M3 12a9 9 0 1 0 3-6.7L3 8" />
      <path d="M3 3v5h5M12 7v5l3 2" />
    </>
  ),
};

export function Icono({ nombre, tamano = 18, className = "", ...props }) {
  return (
    <svg
      viewBox="0 0 24 24"
      width={tamano}
      height={tamano}
      fill="none"
      stroke="currentColor"
      strokeWidth="1.9"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      className={`icono ${className}`.trim()}
      {...props}
    >
      {TRAZOS[nombre] || null}
    </svg>
  );
}
