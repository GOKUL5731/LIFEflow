"use client";

import { useState } from "react";
import { SearchResult } from "@/lib/api";
import { loadVault } from "@/lib/driveVault";
import { ErrorState } from "@/components/states";

export default function AssistantPage() {
  const [query, setQuery] = useState("");
  const [answer, setAnswer] = useState("");
  const [sources, setSources] = useState<SearchResult[]>([]);
  const [error, setError] = useState("");

  async function ask() {
    setError("");
    setAnswer("Checking supporting LIFEflow records...");
    try {
      const token = localStorage.getItem("lifeflow_drive_access_token");
      if (!token) throw new Error("Connect Google Drive before using the assistant.");
      const vault = await loadVault(token);
      const terms = query.toLowerCase().split(/\s+/).filter(Boolean);
      const matches = (vault.documents as any[]).filter((doc) => terms.some((term) => JSON.stringify(doc).toLowerCase().includes(term)));
      setSources(matches.slice(0, 10).map((doc) => ({ id: doc.id, type: "document", title: doc.title || doc.fileName || "Drive document", score: 1, drive_file_id: doc.driveFileId, verified_source: true })) as SearchResult[]);
      setAnswer(matches.length ? `I found ${matches.length} matching Drive record${matches.length === 1 ? "" : "s"}. Open a source to verify its original file in Google Drive.` : "I could not find a matching record in your LIFEflow Vault.");
    } catch (err) {
      setError((err as Error).message);
      setAnswer("");
    }
  }

  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-semibold">AI Assistant</h1>
      <section className="panel p-5">
        <textarea className="min-h-28 w-full rounded-md border border-[#dbe6e1] p-3" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Ask LIFEflow anything..." />
        <button className="mt-3 rounded-md bg-trust px-4 py-2 text-sm font-medium text-white disabled:opacity-50" disabled={!query.trim()} onClick={ask}>Ask</button>
      </section>
      {error ? <ErrorState message={error} /> : null}
      {answer ? <section className="panel p-5 text-sm text-slate-700">{answer}</section> : null}
      {sources.length ? (
        <section className="panel p-5">
          <h2 className="font-semibold">Sources</h2>
          <ul className="mt-3 space-y-2 text-sm">
            {sources.map((source) => <li key={`${source.type}-${source.id}`}>{source.title} ({source.type})</li>)}
          </ul>
        </section>
      ) : null}
    </div>
  );
}
