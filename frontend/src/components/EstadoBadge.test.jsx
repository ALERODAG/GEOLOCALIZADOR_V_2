import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { EstadoBadge } from "./EstadoBadge";

describe("EstadoBadge", () => {
  it("muestra la etiqueta en español del estado", () => {
    render(<EstadoBadge estado="en_curso" />);
    expect(screen.getByText("En curso")).toBeInTheDocument();
  });

  it("aplica la clase del estado para el color", () => {
    render(<EstadoBadge estado="finalizado" />);
    expect(screen.getByText("Finalizado")).toHaveClass("estado-finalizado");
  });

  it("muestra el valor original si el estado es desconocido", () => {
    render(<EstadoBadge estado="personalizado" />);
    expect(screen.getByText("personalizado")).toBeInTheDocument();
  });
});
