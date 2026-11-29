import { createRoot } from "react-dom/client";
// Bundled fonts (no internet needed): Anek is designed for Indian scripts, one family for English, Tamil and Hindi.
import "@fontsource-variable/anek-latin/wdth.css";
import "@fontsource-variable/anek-tamil/wdth.css";
import "@fontsource-variable/anek-devanagari/wdth.css";
import App from "./App";
import "./styles.css";

// No StrictMode: its double-run effects in dev would speak every line twice.
createRoot(document.getElementById("root")!).render(<App />);
