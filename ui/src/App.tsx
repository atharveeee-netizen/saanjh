import { lazy, Suspense } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { LEGACY } from "./routes";

// The console shell is lazy too: the household and operator pages never load it.
const Shell = lazy(() => import("./console/Shell"));
const Overview = lazy(() => import("./console/Overview"));
const CityGrid = lazy(() => import("./console/CityGrid"));
const HomePage = lazy(() => import("./pages/HomePage"));
const Events = lazy(() => import("./console/Events"));
const EventDetail = lazy(() => import("./console/EventDetail"));
const Forecast = lazy(() => import("./console/Forecast"));
const Households = lazy(() => import("./console/Households"));
const Reports = lazy(() => import("./console/Reports"));
const Fleet = lazy(() => import("./console/Fleet"));
const Portfolio = lazy(() => import("./console/Portfolio"));
const WhatIf = lazy(() => import("./console/WhatIf"));
const Settings = lazy(() => import("./console/Settings"));
const DesignPage = lazy(() => import("./pages/DesignPage"));
const ServiceBlueprint = lazy(() => import("./pages/ServiceBlueprint"));
const OperatorApp = lazy(() => import("./operator/OperatorApp"));
const Messages = lazy(() => import("./household/Messages"));
const StatusPage = lazy(() => import("./household/StatusPage"));
const Ussd = lazy(() => import("./household/Ussd"));

/** A hash typed or bookmarked in the old short form (#ussd) after the app has loaded. */
function LegacyOrHome() {
  const { pathname } = useLocation();
  const target = LEGACY[pathname.replace(/^\/+/, "")];
  return <Navigate to={target ?? "/"} replace />;
}

const page = (el: React.ReactNode) => <Suspense fallback={<div aria-busy="true" className="m-4 h-96 animate-pulse rounded-panel bg-sunken" />}>{el}</Suspense>;

export default function App() {
  return (
    <Routes>
      <Route element={page(<Shell />)}>
        <Route index element={page(<Overview />)} />
        <Route path="city" element={page(<CityGrid />)} />
        <Route path="events" element={page(<Events />)} />
        <Route path="events/:id" element={page(<EventDetail />)} />
        <Route path="forecast" element={page(<Forecast />)} />
        <Route path="households" element={page(<Households />)} />
        <Route path="reports" element={page(<Reports />)} />
        <Route path="fleet" element={page(<Fleet />)} />
        <Route path="portfolio" element={page(<Portfolio />)} />
        <Route path="what-if" element={page(<WhatIf />)} />
        <Route path="settings" element={page(<Settings />)} />
      </Route>
      <Route path="home" element={page(<HomePage />)} />
      <Route path="design" element={page(<DesignPage />)} />
      <Route path="design/service-blueprint" element={page(<ServiceBlueprint />)} />
      <Route path="operator/*" element={page(<OperatorApp />)} />
      <Route path="household/messages" element={page(<Messages />)} />
      <Route path="household/status" element={page(<StatusPage />)} />
      <Route path="household/ussd" element={page(<Ussd />)} />
      <Route path="*" element={<LegacyOrHome />} />
    </Routes>
  );
}
