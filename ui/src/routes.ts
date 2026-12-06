/** Legacy short hashes from the MemoryRouter era, mapped to HashRouter paths. */
export const LEGACY: Record<string, string> = {
  overview: "/", home: "/home", city: "/city", events: "/events", forecast: "/forecast", households: "/households", reports: "/reports",
  fleet: "/fleet", portfolio: "/portfolio", whatif: "/what-if", "what-if": "/what-if", settings: "/settings",
  design: "/design", blueprint: "/design/service-blueprint", operator: "/operator",
  messages: "/household/messages", status: "/household/status", ussd: "/household/ussd",
};

/** For "#ussd" returns "/household/ussd"; null for anything already a route ("#/…") or unknown. */
export function legacyHashTarget(hash: string): string | null {
  const token = hash.replace(/^#/, "");
  if (!token || token.startsWith("/")) return null;
  return LEGACY[token] ?? null;
}
