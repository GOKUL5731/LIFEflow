export const API_URL = process.env.NEXT_PUBLIC_API_URL || "";

export type ApiState<T> = {
  loading: boolean;
  data?: T;
  error?: string;
};

let token: string | null = null;

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  if (!token) {
    token = await getDevToken();
  }
  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: {
      ...(options.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      Authorization: `Bearer ${token}`,
      ...(options.headers || {})
    },
    cache: "no-store"
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body?.detail?.error?.message || `Request failed with ${response.status}`);
  }
  return response.json();
}

async function getDevToken(): Promise<string> {
  const email = "preview@lifeflow.example.com";
  const password = "preview-password";
  await fetch(`${API_URL}/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password })
  }).catch(() => undefined);
  const response = await fetch(`${API_URL}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password })
  });
  if (!response.ok) throw new Error("Unable to authenticate preview user.");
  const body = await response.json();
  return body.access_token;
}

export type Dashboard = {
  documents: number;
  tasks_pending: number;
  reminders: number;
  assets: number;
  active_warranties: number;
  recent: TimelineItem[];
};

export type DocumentRecord = {
  id: string;
  title: string;
  type: string;
  category?: string;
  mime_type: string;
  ocr_text: string;
  confidence: number;
  metadata_json: Record<string, unknown>;
  created_at: string;
  source_id: string;
};

export type TaskRecord = {
  id: string;
  title: string;
  description: string;
  status: string;
  priority: string;
  due_at?: string | null;
  confidence: number;
  source_id?: string | null;
};

export type TimelineItem = {
  type: string;
  id: string;
  title: string;
  created_at: string;
};

export type SearchResult = {
  type: string;
  id: string;
  title: string;
  score: number;
  source?: string;
  drive_file_id?: string;
  mime_type?: string;
  document_type?: string;
  snippet?: string;
  verified_source?: boolean;
};

export type DriveScanResult = {
  indexed: Array<{
    document_id: string;
    drive_file_id: string;
    name: string;
    document_type: string;
    text_length: number;
    confidence: number;
  }>;
  errors: Array<{ drive_file_id?: string; name?: string; code: string; message: string }>;
  total_seen: number;
};

export type DriveAgentResponse = {
  answer: string;
  tool?: string;
  result?: Record<string, unknown>;
  sources?: SearchResult[];
  verified?: boolean;
  requires_confirmation?: boolean;
  risk?: string;
  message?: string;
  source?: SearchResult;
  document?: Record<string, unknown>;
};

export type ShareAnalysis = {
  id: string;
  intent: string;
  title: string;
  deadline?: string | null;
  due_at?: string | null;
  recurrence?: string | null;
  priority: string;
  requirements: string[];
  actions: string[];
  confidence: number;
  ambiguities: string[];
  duplicate_candidates: Array<{ id: string; title: string; due_at?: string; similarity: number }>;
  conflict_ids: string[];
  confidence_breakdown: Record<string, number>;
  source_id: string;
  extraction_version: string;
};

export const api = {
  auth: {
    login: async (payload: { email: string; password: string }) => {
      const response = await fetch(`${API_URL}/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!response.ok) throw new Error("Login failed.");
      return response.json() as Promise<{ access_token: string }>;
    },
    register: async (payload: { email: string; password: string }) => {
      const response = await fetch(`${API_URL}/auth/register`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!response.ok) throw new Error("Registration failed.");
      return response.json();
    },
  },
  dashboard: () => request<Dashboard>("/api/dashboard"),
  documents: () => request<DocumentRecord[]>("/api/documents"),
  document: (id: string) => request<DocumentRecord>(`/api/documents/${id}`),
  tasks: () => request<TaskRecord[]>("/api/tasks"),
  reminders: () => request<unknown[]>("/api/reminders"),
  timeline: () => request<TimelineItem[]>("/api/timeline"),
  evidence: () => request<unknown[]>("/api/evidence"),
  assets: () => request<Array<{ id: string; name: string; brand?: string; model?: string }>>("/api/assets"),
  warranties: () => request<unknown[]>("/api/warranties"),
  expenses: () => request<unknown[]>("/api/expenses"),
  bills: () => request<unknown[]>("/api/bills"),
  search: (query: string) => request<{ results: SearchResult[]; method: string; warnings: string[] }>("/api/search", { method: "POST", body: JSON.stringify({ query }) }),
  assistant: (query: string) => request<{ answer: string; sources: SearchResult[]; method: string }>("/api/assistant/query", { method: "POST", body: JSON.stringify({ query }) }),
  drive: {
    scan: (query = "trashed = false", limit = 25) => request<DriveScanResult>("/api/drive/scan", { method: "POST", body: JSON.stringify({ query, limit }) }),
    indexFile: (fileId: string) => request<Record<string, unknown>>(`/api/drive/files/${fileId}/index`, { method: "POST" }),
    memorySearch: (query: string) => request<{ results: SearchResult[]; method: string; warnings: string[] }>(`/api/drive/memory/search?q=${encodeURIComponent(query)}`),
    retrieve: (documentId: string) => request<Record<string, unknown>>(`/api/drive/documents/${documentId}/retrieve`),
    agent: (query: string, options: { confirmed?: boolean; target_folder_id?: string } = {}) => request<DriveAgentResponse>("/api/drive/agent", { method: "POST", body: JSON.stringify({ query, ...options }) }),
    createFolder: (name: string, parent_id?: string) => request<Record<string, unknown>>("/api/drive/folders", { method: "POST", body: JSON.stringify({ name, parent_id }) }),
  },
  analyzeShare: (text: string) => request<ShareAnalysis>("/api/share/analyze", { method: "POST", body: JSON.stringify({ text }) }),
  confirmAction: (candidate_id: string, create_reminder = true) => request<Record<string, unknown>>("/api/actions/confirm", { method: "POST", body: JSON.stringify({ candidate_id, create_reminder }) }),
  rejectAction: (candidate_id: string, reason = "") => request<Record<string, unknown>>("/api/actions/reject", { method: "POST", body: JSON.stringify({ candidate_id, reason }) }),
  createTaskFromText: (text: string) => request<Record<string, unknown>>("/api/capture/text", { method: "POST", body: JSON.stringify({ text }) }),
  createTask: (title: string, description = "") => request<TaskRecord>("/api/tasks", { method: "POST", body: JSON.stringify({ title, description }) }),
  updateTask: (id: string, status: string) => request<TaskRecord>(`/api/tasks/${id}`, { method: "PATCH", body: JSON.stringify({ status, reason: "Updated from web preview." }) }),
  uploadDocument: (file: File) => {
    const form = new FormData();
    form.append("upload", file);
    return request<Record<string, unknown>>("/api/documents/upload", { method: "POST", body: form });
  },
  downloadDocument: async (id: string, filename: string) => {
    if (!token) token = await getDevToken();
    const response = await fetch(`${API_URL}/documents/${id}/download`, {
      headers: { Authorization: `Bearer ${token}` }
    });
    if (!response.ok) throw new Error("Download failed.");
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    link.click();
    URL.revokeObjectURL(url);
  }
};
