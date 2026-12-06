import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { mode, resetActions } from "../data/api";
import { setOperatorName, useOperatorName } from "../data/hooks";
import { useReplay } from "../data/replay";
import { Panel } from "../design/data";
import { Button, TextField, Toggle, useToast } from "../design/primitives";

export default function Settings() {
  const { staleMeter, setStaleMeter } = useReplay();
  const qc = useQueryClient();
  const toast = useToast();
  const savedName = useOperatorName();
  const [name, setName] = useState(savedName);
  const [apiUrl, setApiUrl] = useState(() => { try { return localStorage.getItem("saanjh.api") || ""; } catch { return ""; } });
  const [apiToken, setApiToken] = useState(() => { try { return localStorage.getItem("saanjh.api_token") || ""; } catch { return ""; } });
  const saveApi = () => {
    const clean = apiUrl.trim().replace(/\/+$/, "");
    if (clean && !/^https?:\/\//i.test(clean) && !clean.startsWith("/")) {
      toast({ title: "Invalid API address", body: "Use http://..., https://..., or a root-relative path.", tone: "alarm" });
      return;
    }
    try {
      setApiUrl(clean);
      if (clean) localStorage.setItem("saanjh.api", clean); else localStorage.removeItem("saanjh.api");
      const tok = apiToken.trim();
      if (tok) localStorage.setItem("saanjh.api_token", tok); else localStorage.removeItem("saanjh.api_token");
      toast({ title: "Data source saved", body: "Reload the page to switch." });
    } catch { toast({ title: "Could not save", body: "This browser blocks local storage.", tone: "warn" }); }
  };
  return (
    <div className="flex max-w-3xl flex-col gap-4">
      <h1 className="text-lg">Settings</h1>
      <Panel title="Operator">
        <form className="flex flex-col gap-3 p-4" onSubmit={(e) => {
          e.preventDefault();
          setOperatorName(name);
          toast({ title: "Operator saved", body: name.trim() ? `Approvals from this browser are logged as ${name.trim()}.` : "Name cleared. Approvals will be logged as an unnamed operator." });
        }}>
          <TextField id="operator-name" label="Operator name / ID" value={name} onChange={(e) => setName(e.target.value)}
            placeholder="e.g. A. Verma, JE-0423" autoComplete="name"
            hint="Recorded with every approval, modification and cancellation in the decision log. Saved in this browser." />
          <div><Button type="submit">Save operator</Button></div>
        </form>
      </Panel>
      <Panel title="Data source">
        <div className="flex flex-col gap-3 p-4">
          <p className="text-sm text-muted">Now reading: <b className="text-ink">{mode === "api" ? "SAANJH API" : "bundled replay data"}</b>. Every value is simulated on inputs calibrated to real data.</p>
          <TextField id="api-url" label="API address (leave empty for bundled data)" placeholder="http://localhost:8000"
            value={apiUrl} onChange={(e) => setApiUrl(e.target.value)} hint="Start the API with: uvicorn backend.main:app --port 8000" />
          <TextField id="api-token" type="password" label="API token (write access)" value={apiToken} autoComplete="off"
            onChange={(e) => setApiToken(e.target.value)}
            hint="Bearer token issued via SAANJH_API_TOKEN on the server. Approvals are logged under the name tied to this token. Stored in this browser only." />
          <div><Button onClick={saveApi}>Save data source</Button></div>
        </div>
      </Panel>
      <Panel title="Training and demonstration">
        <div className="flex flex-col gap-4 p-4">
          <Toggle id="stale-toggle" label="Simulate delayed meter data" checked={staleMeter} onCheckedChange={setStaleMeter} />
          <div className="flex flex-wrap items-center gap-3">
            <Button variant="destructive" onClick={() => { resetActions(); qc.invalidateQueries(); toast({ title: "Operator actions cleared", body: "Approvals and cancellations made in this browser were removed." }); }}>
              Clear operator actions
            </Button>
            <span className="text-sm text-muted">Removes approvals, modifications and cancellations stored in this browser.</span>
          </div>
        </div>
      </Panel>
      <Panel title="Keyboard shortcuts">
        <dl className="grid grid-cols-[120px_1fr] gap-y-2 p-4 text-sm">
          <dt className="font-cond font-semibold">g o / g e</dt><dd className="m-0">Overview, Events</dd>
          <dt className="font-cond font-semibold">g f / g h / g r</dt><dd className="m-0">Forecast, Households, Reports</dd>
          <dt className="font-cond font-semibold">g t / g p / g w</dt><dd className="m-0">Transformers, Portfolio, What-if</dd>
          <dt className="font-cond font-semibold">g s</dt><dd className="m-0">Settings</dd>
          <dt className="font-cond font-semibold">/</dt><dd className="m-0">Search on Events and Households</dd>
          <dt className="font-cond font-semibold">a</dt><dd className="m-0">Approve the plan in the focused Next deficit window panel</dd>
        </dl>
      </Panel>
    </div>
  );
}
