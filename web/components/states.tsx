export function LoadingState({ label = "Loading LIFEflow records..." }: { label?: string }) {
  return <div className="panel p-5 text-sm text-slate-600">{label}</div>;
}

export function ErrorState({ message }: { message: string }) {
  return <div className="panel border-red-200 bg-red-50 p-5 text-sm text-red-800">{message}</div>;
}

export function EmptyState({ title, action }: { title: string; action?: string }) {
  return (
    <div className="panel p-6 text-sm text-slate-600">
      <div className="font-medium text-ink">{title}</div>
      {action ? <div className="mt-1">{action}</div> : null}
    </div>
  );
}

export function Confidence({ value }: { value: number }) {
  const percent = Math.round(value * 100);
  return <span className="rounded bg-signal px-2 py-1 text-xs font-medium text-ink">{percent}% confidence</span>;
}

