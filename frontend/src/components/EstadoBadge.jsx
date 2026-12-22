import { ETIQUETAS_ESTADO } from "../utils/geo";

export function EstadoBadge({ estado, className = "" }) {
  return (
    <span className={`estado-badge estado-${estado} ${className}`.trim()}>
      <span className="estado-punto" aria-hidden="true" />
      {ETIQUETAS_ESTADO[estado] || estado}
    </span>
  );
}
