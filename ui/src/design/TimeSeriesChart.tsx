import { lazy, Suspense } from "react";
import type { ChartProps } from "./chartTypes";

export type { ChartProps, ChartWindow, RefLine, Series } from "./chartTypes";

// uPlot is only loaded by screens that draw a chart.
const Impl = lazy(() => import("./TimeSeriesChartImpl"));

export function TimeSeriesChart(props: ChartProps) {
  return (
    <Suspense fallback={<div aria-hidden className="animate-pulse rounded-panel bg-sunken" style={{ height: (props.height ?? 260) + 28 }} />}>
      <Impl {...props} />
    </Suspense>
  );
}
