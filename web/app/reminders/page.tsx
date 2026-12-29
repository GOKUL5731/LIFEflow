"use client";

import { api } from "@/lib/api";
import { useApi } from "@/components/useApi";
import { EmptyState, ErrorState, LoadingState } from "@/components/states";

type Reminder = {
  id: string;
  task_id?: string | null;
  event_id?: string | null;
  remind_at: string;
  recurrence?: string | null;
  status: string;
  source_id?: string | null;
};

function bucket(reminder: Reminder): string {
  if (reminder.status !== "SCHEDULED") return reminder.status;
  const date = new Date(reminder.remind_at);
  const now = new Date();
  const tomorrow = new Date(now);
  tomorrow.setDate(now.getDate() + 1);
  if (date.toDateString() === now.toDateString()) return "Today";
  if (date.toDateString() === tomorrow.toDateString()) return "Tomorrow";
  if (date.getTime() - now.getTime() < 7 * 24 * 60 * 60 * 1000) return "This week";
  if (reminder.recurrence) return "Recurring";
  return "Upcoming";
}

export default function RemindersPage() {
  const { data, loading, error } = useApi(() => api.reminders() as Promise<Reminder[]>);
  const buckets = ["Today", "Tomorrow", "This week", "Upcoming", "Recurring", "SENT", "FAILED", "CANCELLED"];
  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-semibold">Reminders</h1>
      {loading ? <LoadingState label="Loading reminder schedules..." /> : null}
      {error ? <ErrorState message={error} /> : null}
      {data && !data.length ? <EmptyState title="No reminders scheduled." action="Confirmed actions with due dates will create persistent reminder records." /> : null}
      {buckets.map((name) => {
        const reminders = (data || []).filter((reminder) => bucket(reminder) === name);
        if (!reminders.length) return null;
        return (
          <section className="space-y-2" key={name}>
            <h2 className="text-sm font-semibold uppercase text-slate-500">{name}</h2>
            {reminders.map((reminder) => (
              <article className="panel p-4" key={reminder.id}>
                <div className="font-medium">{new Date(reminder.remind_at).toLocaleString()}</div>
                <div className="text-sm text-slate-600">Status: {reminder.status}</div>
                <div className="text-sm text-slate-600">Linked: {reminder.task_id || reminder.event_id || "none"}</div>
                {reminder.recurrence ? <div className="text-sm text-slate-600">Recurrence: {reminder.recurrence}</div> : null}
              </article>
            ))}
          </section>
        );
      })}
    </div>
  );
}

