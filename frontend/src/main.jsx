import { createRoot } from "react-dom/client";
import "@fontsource-variable/fraunces";
import "@fontsource-variable/manrope";
import App from "./App.jsx";
import "./styles.css";
import "./theme.css";

createRoot(document.getElementById("root")).render(<App />);
