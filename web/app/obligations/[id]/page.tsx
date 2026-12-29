import ObligationDetailClient from "./client";

export function generateStaticParams() {
  return [{ id: "preview" }];
}

export default function ObligationDetailPage() {
  return <ObligationDetailClient />;
}
