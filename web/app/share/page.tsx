"use client";

import { useState } from "react";
import { api, ShareAnalysis } from "@/lib/api";
import { Confidence, ErrorState } from "@/components/states";

export default function SharePage() {
  const [text, setText] = useState("Submit the project report on Friday before 5 PM.\nBring the printed copy and presentation.");
  const [analysis, setAnalysis] = useState<ShareAnalysis | null>(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  async function analyze() {
    setError("");
    setMessage("Analyzing shared content...");
    try {
      setAnalysis(await api.analyzeShare(text));
      setMessage("");
    } catch (err) {
      setError((err as Error).message);
      setMessage("");
    }
  }

  async function createTasks() {
    if (!analysis) return;
    await api.confirmAction(analysis.id, true);
    setMessage("Confirmed. LIFEflow created the real task/event and reminder records.");
  }

  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-semibold">Share-to-Remember</h1>
      {error ? <ErrorState message={error} /> : null}
      {message ? <div className="panel p-4 text-sm text-slate-700">{message}</div> : null}
      <section className="panel p-5">
        <label className="text-sm font-medium" htmlFor="share-text">Paste a WhatsApp message, email, screenshot text, or any other content:</label>
        <textarea id="share-text" className="mt-3 min-h-44 w-full rounded-md border border-[#dbe6e1] p-3" value={text} onChange={(event) => setText(event.target.value)} />
        <button className="mt-3 rounded-md bg-trust px-4 py-2 text-sm font-medium text-white" onClick={analyze}>Analyze</button>
      </section>
      {analysis ? (
        <section className="panel p-5">
          <div className="text-sm text-slate-500">I found a potential {analysis.intent.toLowerCase()}.</div>
          <h2 className="mt-1 text-xl font-semibold">{analysis.title}</h2>
          <div className="mt-3">{analysis.deadline ? new Date(analysis.deadline).toLocaleString() : "No deadline detected"}</div>
          <div className="mt-1 text-sm text-slate-600">Priority: {analysis.priority}</div>
          <div className="mt-1 text-sm text-slate-600">Source: {analysis.source_id}</div>
          <div className="mt-3"><Confidence value={analysis.confidence} /></div>
          {analysis.recurrence ? <div className="mt-3 rounded bg-mist p-2 text-sm">Recurrence: {analysis.recurrence}</div> : null}
          <ul className="mt-4 list-disc space-y-1 pl-5 text-sm">
            {analysis.actions.map((action) => <li key={action}>{action}</li>)}
          </ul>
          {analysis.ambiguities.length ? <div className="mt-4 rounded-md border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">{analysis.ambiguities.join(" ")}</div> : null}
          {analysis.duplicate_candidates.length ? <div className="mt-4 rounded-md border border-sky-200 bg-sky-50 p-3 text-sm text-sky-900">Possible duplicate: {analysis.duplicate_candidates[0].title}</div> : null}
          {analysis.conflict_ids.length ? <div className="mt-4 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-900">Conflicting deadline detected. Review conflicts before treating this as authoritative.</div> : null}
          <div className="mt-5 flex flex-wrap gap-2">
            <button className="rounded-md bg-trust px-4 py-2 text-sm font-medium text-white" onClick={createTasks}>Create Task</button>
            <button className="rounded-md border px-4 py-2 text-sm" onClick={() => setMessage("Saved as an action candidate only.")}>Save Only</button>
            <button className="rounded-md border px-4 py-2 text-sm" onClick={async () => { await api.rejectAction(analysis.id, "Ignored from web preview."); setAnalysis(null); }}>Ignore</button>
          </div>
        </section>
      ) : null}
    </div>
  );
}
