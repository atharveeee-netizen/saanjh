import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React from "react";
import ReactDOM from "react-dom/client";
import { MemoryRouter } from "react-router-dom";
import App from "./App";
import { ReplayProvider } from "./data/replay";
import { ToastProvider, TooltipProvider } from "./design/primitives";
import "./index.css";

const START: Record<string, string> = {
  home: "/", overview: "/overview", city: "/city", events: "/events", forecast: "/forecast", households: "/households", reports: "/reports",
  fleet: "/fleet", portfolio: "/portfolio", whatif: "/what-if", "what-if": "/what-if", settings: "/settings", design: "/design", blueprint: "/design/service-blueprint",
  operator: "/operator", messages: "/household/messages", status: "/household/status", ussd: "/household/ussd",
};
const token = window.location.hash.replace(/^#/, "");
const initial = START[token] ?? "/";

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
          <MemoryRouter initialEntries={[initial]}>
            <ReplayProvider>
              <App />
            </ReplayProvider>
          </MemoryRouter>
        </ToastProvider>
      </TooltipProvider>
    </QueryClientProvider>
  </React.StrictMode>,
);
