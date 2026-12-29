"use client";

import { useSearchParams } from "next/navigation";
import { Confidence, ErrorState, LoadingState } from "@/components/states";
import { useDriveVault } from "@/lib/useDriveVault";

export default function DocumentDetailPage() {
  const params = useSearchParams();
  const { vault, loading, error } = useDriveVault();
  const data = (vault?.documents as any[] | undefined)?.find((doc) => doc.id === params.get("document"));
  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-semibold">Document Detail</h1>
      {loading ? <LoadingState label="Loading document..." /> : null}
      {error ? <ErrorState message={error} /> : null}
      {data ? (
        <div className="grid gap-4 lg:grid-cols-[1fr_380px]">
          <section className="panel p-5">
            <h2 className="text-lg font-semibold">{data.title || data.fileName || "Untitled document"}</h2>
            <div className="mt-3 rounded-md border border-[#dbe6e1] bg-mist p-4 text-sm text-slate-700">
              Original source is stored in Google Drive.
            </div>
            {data.webViewLink ? (
              <a className="mt-4 inline-flex rounded-md bg-trust px-4 py-2 text-sm font-medium text-white" href={data.webViewLink} target="_blank" rel="noreferrer">Open in Drive</a>
            ) : null}
          </section>
          <aside className="space-y-4">
            <section className="panel p-5">
              <h2 className="text-lg font-semibold">Metadata</h2>
              <dl className="mt-3 space-y-2 text-sm">
                <div><dt className="text-slate-500">Type</dt><dd>{data.type || data.mimeType || "Drive file"}</dd></div>
                <div><dt className="text-slate-500">Category</dt><dd>{data.category || "Uncategorized"}</dd></div>
                <div><dt className="text-slate-500">Drive File ID</dt><dd className="break-all">{data.driveFileId || data.googleDriveFileId || "Unavailable"}</dd></div>
                <div><dt className="text-slate-500">Confidence</dt><dd><Confidence value={data.confidence ?? 1} /></dd></div>
              </dl>
            </section>
            <section className="panel p-5">
              <h2 className="text-lg font-semibold">Extracted Fields</h2>
              <pre className="mt-3 overflow-auto rounded-md bg-mist p-3 text-xs">{JSON.stringify(data.extractedFields || data.metadata_json?.extracted_fields || {}, null, 2)}</pre>
            </section>
          </aside>
          <section className="panel p-5 lg:col-span-2">
            <h2 className="text-lg font-semibold">OCR</h2>
            <p className="mt-3 whitespace-pre-wrap text-sm text-slate-700">{data.ocrText || data.ocr_text || "OCR text is unavailable for this Drive metadata record."}</p>
          </section>
        </div>
      ) : null}
    </div>
  );
}
