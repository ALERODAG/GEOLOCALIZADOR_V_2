import { Home } from "./pages/Home";
import { Notificacion } from "./components/Notificacion";

export default function App() {
  return (
    <div className="app-shell">
      <Home />
      <Notificacion />
    </div>
  );
}