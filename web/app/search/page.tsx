"use client";

import Link from "next/link";
import { useState } from "react";
import { api, SearchResult } from "@/lib/api";
import { EmptyState, ErrorState } from "@/components/states";

export default function SearchPage() {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchResult[]>([]);
  const [error, setError] = useState("");
  const [status, setStatus] = useState("");

  async function runSearch() {
    setError("");
    setStatus("Searching your records...");
    try {
      const response = await api.search(query);
      setResults(response.results);
      setStatus(response.warnings.join(" "));
    } catch (err) {
      setError((err as Error).message);
      setStatus("");
    }
  }

  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-semibold">Search</h1>
      <section className="panel flex flex-col gap-3 p-4 sm:flex-row">
        <input className="min-w-0 flex-1 rounded-md border border-[#dbe6e1] p-2" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="AWS, documents related to my laptop..." />
        <button className="rounded-md bg-trust px-4 py-2 text-sm font-medium text-white disabled:opacity-50" disabled={!query.trim()} onClick={runSearch}>Search</button>
      </section>
      {error ? <ErrorState message={error} /> : null}
      {status ? <div className="text-sm text-slate-600">{status}</div> : null}
      {!results.length ? <EmptyState title="No search results yet." action="Search uses a real lexical backend baseline in this phase." /> : null}
      {results.map((result) => (
              <Link className="panel block p-4" href={result.type === "document" ? `/documents/preview?document=${encodeURIComponent(result.id)}` : "/tasks"} key={`${result.type}-${result.id}`}>
          <div className="font-medium">{result.title}</div>
          <div className="text-sm text-slate-600">{result.type} - relevance {result.score}</div>
        </Link>
      ))}
    </div>
  );
}
