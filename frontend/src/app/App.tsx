import { Route, Routes } from "react-router-dom";

import { AppShell } from "../components/AppShell";
import { pages } from "./routes";

export function App() {
  return (
    <AppShell>
      <Routes>
        {pages.map((page) => (
          <Route key={page.path} path={page.path} element={<page.Page />} />
        ))}
      </Routes>
    </AppShell>
  );
}
