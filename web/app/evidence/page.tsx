"use client";

import { api } from "@/lib/api";
import { useApi } from "@/components/useApi";
import { EmptyState, ErrorState, LoadingState } from "@/components/states";

export default function EvidencePage() {
  const { data, loading, error } = useApi(api.evidence);
  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-semibold">Evidence</h1>
      {loading ? <LoadingState label="Checking related evidence..." /> : null}
      {error ? <ErrorState message={error} /> : null}
      {data && !data.length ? <EmptyState title="No evidence yet." action="Payment confirmations, submission receipts, and proof records will appear here." /> : null}
      <pre className="panel overflow-auto p-4 text-xs">{data && data.length ? JSON.stringify(data, null, 2) : ""}</pre>
    </div>
  );
}

