import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React from "react";
import ReactDOM from "react-dom/client";
import { HashRouter } from "react-router-dom";
import App from "./App";
import { ReplayProvider } from "./data/replay";
import { ToastProvider, TooltipProvider } from "./design/primitives";
import { legacyHashTarget } from "./routes";
import "./fonts";
import "./index.css";

// Old short links (#overview, #ussd, #whatif …) become real routes (#/, #/household/ussd, #/what-if …).
const legacy = legacyHashTarget(window.location.hash);
if (legacy) window.history.replaceState(window.history.state, "", `#${legacy}`);

try {
  const t = localStorage.getItem("saanjh.theme");
  if (t === "dark" || t === "light") document.documentElement.setAttribute("data-theme", t);
} catch { /* storage unavailable */ }

const qc = new QueryClient({ defaultOptions: { queries: { staleTime: Infinity, retry: 1, refetchOnWindowFocus: false } } });

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <QueryClientProvider client={qc}>
      <TooltipProvider>
        <ToastProvider>
          <HashRouter>
            <ReplayProvider>
              <App />
            </ReplayProvider>
          </HashRouter>
        </ToastProvider>
      </TooltipProvider>
    </QueryClientProvider>
  </React.StrictMode>,
);

// Offline support for the SHG operator app: production builds only (the dev server must not be cached),
// and never in the single-file artifact build.
if (import.meta.env.PROD && import.meta.env.MODE !== "artifact" && "serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("./sw.js").catch(() => { /* offline support unavailable; app still works online */ });
  });
}
