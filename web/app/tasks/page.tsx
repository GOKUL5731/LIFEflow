"use client";

import { useState } from "react";
import { api, TaskRecord } from "@/lib/api";
import { useApi } from "@/components/useApi";
import { Confidence, EmptyState, ErrorState, LoadingState } from "@/components/states";

const sections = ["PENDING", "IN_PROGRESS", "BLOCKED", "PARTIAL", "COMPLETED", "EXPIRED", "CANCELLED"];

export default function TasksPage() {
  const { data, loading, error, reload } = useApi(api.tasks);
  const [title, setTitle] = useState("");

  async function createTask() {
    await api.createTask(title);
    setTitle("");
    reload();
  }

  async function move(task: TaskRecord, status: string) {
    await api.updateTask(task.id, status);
    reload();
  }

  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-semibold">Tasks</h1>
      <section className="panel flex flex-col gap-3 p-4 sm:flex-row">
        <input className="min-w-0 flex-1 rounded-md border border-[#dbe6e1] p-2" value={title} onChange={(event) => setTitle(event.target.value)} placeholder="Create a task..." />
        <button className="rounded-md bg-trust px-4 py-2 text-sm font-medium text-white disabled:opacity-50" disabled={!title.trim()} onClick={createTask}>Create</button>
      </section>
      {loading ? <LoadingState label="Loading tasks..." /> : null}
      {error ? <ErrorState message={error} /> : null}
      {data && !data.length ? <EmptyState title="You're all clear." action="No pending tasks." /> : null}
      <div className="grid gap-4 lg:grid-cols-2">
        {sections.map((section) => {
          const tasks = (data || []).filter((task) => task.status === section);
          if (!tasks.length) return null;
          return (
            <section className="space-y-2" key={section}>
              <h2 className="text-sm font-semibold uppercase text-slate-500">{section.replace("_", " ")}</h2>
              {tasks.map((task) => (
                <article className="panel p-4" key={task.id}>
                  <div className="font-medium">{task.title}</div>
                  <div className="mt-1 text-sm text-slate-600">{task.due_at ? new Date(task.due_at).toLocaleString() : "No deadline"}</div>
                  <div className="mt-3 flex flex-wrap items-center gap-2">
                    <Confidence value={task.confidence} />
                    {task.status === "PENDING" ? <button className="rounded border px-2 py-1 text-xs" onClick={() => move(task, "IN_PROGRESS")}>Start</button> : null}
                    {["PENDING", "IN_PROGRESS", "PARTIAL"].includes(task.status) ? <button className="rounded border px-2 py-1 text-xs" onClick={() => move(task, "COMPLETED")}>Complete</button> : null}
                    {["PENDING", "IN_PROGRESS", "PARTIAL"].includes(task.status) ? <button className="rounded border px-2 py-1 text-xs" onClick={() => move(task, "BLOCKED")}>Block</button> : null}
                    {task.status !== "COMPLETED" && task.status !== "CANCELLED" ? <button className="rounded border px-2 py-1 text-xs" onClick={() => move(task, "CANCELLED")}>Cancel</button> : null}
                  </div>
                </article>
              ))}
            </section>
          );
        })}
      </div>
    </div>
  );
}

