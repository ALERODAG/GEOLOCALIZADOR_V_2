import { createRoot } from "react-dom/client";
import { App } from "./src/App";

const container = document.getElementById("root") as HTMLDivElement | null;
if (container) {
  const root = createRoot(container);
  root.render(<App />);
} else {
  console.error("No se encontró el elemento root");
}