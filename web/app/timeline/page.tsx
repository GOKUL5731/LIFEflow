"use client";

import Link from "next/link";
import { api } from "@/lib/api";
import { useApi } from "@/components/useApi";
import { EmptyState, ErrorState, LoadingState } from "@/components/states";

export default function TimelinePage() {
  const { data, loading, error } = useApi(api.timeline);
  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-semibold">Timeline</h1>
      {loading ? <LoadingState label="Loading timeline..." /> : null}
      {error ? <ErrorState message={error} /> : null}
      {data && !data.length ? <EmptyState title="No activity yet." action="Captured documents and created tasks will appear here." /> : null}
      <div className="space-y-3">
        {data?.map((item) => (
          <Link className="panel block p-4" href={item.type === "document" ? `/documents/preview?document=${encodeURIComponent(item.id)}` : "/tasks"} key={`${item.type}-${item.id}`}>
            <div className="text-sm text-slate-500">{new Date(item.created_at).toLocaleString()}</div>
            <div className="font-medium">{item.title}</div>
            <div className="text-xs uppercase text-slate-500">{item.type}</div>
          </Link>
        ))}
      </div>
    </div>
  );
}
