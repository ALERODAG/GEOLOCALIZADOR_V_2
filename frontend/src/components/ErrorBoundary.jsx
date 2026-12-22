import { Component } from "react";

export class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { error: null };
  }

  static getDerivedStateFromError(error) {
    return { error };
  }

  componentDidCatch(error, info) {
    console.error("Error de interfaz", error, info);
  }

  render() {
    if (this.state.error) {
      return (
        <div className="pantalla-error">
          <h1>Ocurrió un error en la interfaz</h1>
          <p>{this.state.error.message}</p>
          <button
            type="button"
            className="boton boton-primario"
            onClick={() => window.location.reload()}
          >
            Recargar aplicación
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
