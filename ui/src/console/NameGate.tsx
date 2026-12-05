import { Link } from "react-router-dom";
import { useOperatorName } from "../data/hooks";

/**
 * Approval needs a named operator. Shown next to every Approve button while no name is set;
 * the button itself is disabled. Settings → Operator saves the name in this browser.
 */
export function NameGate({ action = "approve, modify or cancel a plan" }: { action?: string }) {
  const name = useOperatorName();
  if (name) return null;
  return (
    <p role="note" data-testid="name-gate" className="rounded-ctl border border-l-4 border-rule border-l-warn px-3 py-2 text-sm">
      To {action}, first <Link to="/settings" className="font-semibold text-accent underline">set your operator name in Settings</Link>.
      Every decision is logged with the name of the person who made it.
    </p>
  );
}
