import * as RToast from "@radix-ui/react-toast";
import { X } from "lucide-react";
import React, { createContext, useCallback, useContext, useState } from "react";

// Providers mounted by main.tsx. Kept apart from primitives.tsx so the entry chunk does not pull in
// every Radix component (dialog, select, tabs …) that only the lazy routes use.
import { cx } from "./cx";

type ToastItem = { id: number; title: string; body?: string; tone?: "ok" | "warn" | "alarm" };
const ToastCtx = createContext<(t: Omit<ToastItem, "id">) => void>(() => {});
export const useToast = () => useContext(ToastCtx);

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const push = useCallback((t: Omit<ToastItem, "id">) => setItems((x) => [...x, { ...t, id: Date.now() + Math.random() }]), []);
  return (
    <ToastCtx.Provider value={push}>
      <RToast.Provider swipeDirection="right" duration={5000}>
        {children}
        {items.map((t) => (
          <RToast.Root key={t.id} onOpenChange={(o) => !o && setItems((x) => x.filter((y) => y.id !== t.id))}
            className={cx("flex items-start gap-3 rounded-ctl border border-rule border-l-4 bg-raised px-4 py-3 shadow-float",
              t.tone === "alarm" ? "border-l-alarm" : t.tone === "warn" ? "border-l-warn" : "border-l-ok")}>
            <div className="flex-1">
              <RToast.Title className="text-base font-semibold">{t.title}</RToast.Title>
              {t.body && <RToast.Description className="text-sm text-muted">{t.body}</RToast.Description>}
            </div>
            <RToast.Close aria-label="Dismiss" className="text-muted hover:text-ink"><X size={14} /></RToast.Close>
          </RToast.Root>
        ))}
        <RToast.Viewport className="fixed bottom-4 right-4 z-[60] flex w-[min(380px,calc(100vw-32px))] flex-col gap-2 outline-none" />
      </RToast.Provider>
    </ToastCtx.Provider>
  );
}

