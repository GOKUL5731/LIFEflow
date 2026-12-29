import DocumentDetailClient from "./client";

export function generateStaticParams() {
  return [{ id: "preview" }];
}

export default function DocumentDetailPage() {
  return <DocumentDetailClient />;
}
