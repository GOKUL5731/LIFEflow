"use client";

import Link from "next/link";
import { Confidence, EmptyState, ErrorState, LoadingState } from "@/components/states";
import { useDriveVault } from "@/lib/useDriveVault";

export default function DocumentsPage() {
  const { vault, loading, error } = useDriveVault();
  const data = (vault?.documents ?? []) as any[];
  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-semibold">Documents</h1>
      {loading ? <LoadingState label="Loading documents..." /> : null}
      {error ? <ErrorState message={error} /> : null}
      {data && !data.length ? <EmptyState title="No documents yet." action="Capture your first document." /> : null}
      <div className="grid gap-3">
        {data?.map((doc) => (
          <Link className="panel p-4 hover:border-trust" href={`/documents/preview?document=${encodeURIComponent(doc.id)}`} key={doc.id}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="font-medium">{doc.title || doc.fileName || "Untitled document"}</div>
                <div className="text-sm text-slate-600">{doc.type || doc.mimeType || "Drive file"}</div>
              </div>
              <Confidence value={doc.confidence ?? 1} />
            </div>
          </Link>
        ))}
      </div>
    </div>
  );
}
