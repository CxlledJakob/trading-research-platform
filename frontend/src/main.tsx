import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";

import "@fontsource-variable/inter";

import { App } from "./app/App";
import "./design/tokens.css";
import "./design/components.css";
import "./design/base.css";
import "./app/shell.css";
import { startTheme } from "./design/theme";

startTheme();

const root = document.getElementById("root");
if (root === null) {
  throw new Error("root element is missing");
}

createRoot(root).render(
  <StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </StrictMode>,
);
