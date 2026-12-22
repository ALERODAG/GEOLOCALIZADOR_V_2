import { Header } from "../components/Header";
import { DestinosPanel } from "../components/DestinosPanel";
import { MapPanel } from "../components/MapPanel";
import { useApp } from "../context/AppContext";

export function Home() {
  const {
    direcciones,
    origen,
    ruta,
    ubicacionActual,
    seleccionadas,
  } = useApp();

  return (
    <>
      <Header />
      <main className="app-main">
        <section className="mapa-contenedor" aria-label="Mapa de direcciones">
          <MapPanel
            direcciones={direcciones}
            origen={origen}
            ruta={ruta}
            ubicacionActual={ubicacionActual}
            seleccionadas={seleccionadas}
          />
        </section>
        <aside className="app-lateral">
          <DestinosPanel />
        </aside>
      </main>
    </>
  );
}
