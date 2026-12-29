const DRIVE_FILES = "https://www.googleapis.com/drive/v3/files";
const DRIVE_UPLOADS = "https://www.googleapis.com/upload/drive/v3/files";
const VAULT_NAME = "LIFEflow Vault.json";

export type LifeVault = {
  version: 1;
  updatedAt: string;
  documents: unknown[];
  expenses: unknown[];
  assets: unknown[];
  warranties: unknown[];
  reminders: unknown[];
  intelligence: unknown[];
};

function rememberVaultFileId(id: string) {
  if (typeof window !== "undefined") {
    localStorage.setItem("lifeflow_vault_file_id", id);
  }
}

function emptyVault(): LifeVault {
  return {
    version: 1,
    updatedAt: new Date().toISOString(),
    documents: [],
    expenses: [],
    assets: [],
    warranties: [],
    reminders: [],
    intelligence: [],
  };
}

export async function loadVault(token: string): Promise<LifeVault> {
  const query = encodeURIComponent(`name='${VAULT_NAME}' and trashed=false`);
  const response = await fetch(`${DRIVE_FILES}?q=${query}&spaces=drive&fields=files(id,name)`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) throw new Error("Unable to find the LIFEflow vault in Drive.");
  const files = (await response.json()).files ?? [];
  if (!files.length) return emptyVault();
  rememberVaultFileId(files[0].id);
  const content = await fetch(`${DRIVE_FILES}/${files[0].id}?alt=media`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!content.ok) throw new Error("Unable to read the LIFEflow vault from Drive.");
  return { ...emptyVault(), ...(await content.json()) };
}

export async function saveVault(token: string, vault: LifeVault) {
  const query = encodeURIComponent(`name='${VAULT_NAME}' and trashed=false`);
  const existing = await fetch(`${DRIVE_FILES}?q=${query}&spaces=drive&fields=files(id)`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  const files = (await existing.json()).files ?? [];
  const metadata = { name: VAULT_NAME, mimeType: "application/json" };
  const body = JSON.stringify({ ...vault, updatedAt: new Date().toISOString() });
  const boundary = `lifeflow-${Date.now()}`;
  const multipart = [
    `--${boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n${JSON.stringify(metadata)}\r\n`,
    `--${boundary}\r\nContent-Type: application/json\r\n\r\n${body}\r\n--${boundary}--`,
  ].join("");
  const target = files.length ? `${DRIVE_UPLOADS}/${files[0].id}?uploadType=multipart` : `${DRIVE_UPLOADS}?uploadType=multipart`;
  const response = await fetch(target, {
    method: files.length ? "PATCH" : "POST",
    headers: { Authorization: `Bearer ${token}`, "Content-Type": `multipart/related; boundary=${boundary}` },
    body: multipart,
  });
  if (!response.ok) throw new Error("Unable to save the LIFEflow vault to Drive.");
  const saved = await response.json();
  if (saved?.id) rememberVaultFileId(saved.id);
  return saved?.id as string | undefined;
}

export async function uploadDriveFile(token: string, file: File) {
  const metadata = { name: file.name, mimeType: file.type || "application/octet-stream" };
  const boundary = `lifeflow-file-${Date.now()}`;
  const bytes = await file.arrayBuffer();
  const prefix = `--${boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n${JSON.stringify(metadata)}\r\n--${boundary}\r\nContent-Type: ${metadata.mimeType}\r\n\r\n`;
  const suffix = `\r\n--${boundary}--`;
  const payload = new Blob([prefix, bytes, suffix]);
  const response = await fetch(`${DRIVE_UPLOADS}?uploadType=multipart&fields=id,name,mimeType,size`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}`, "Content-Type": `multipart/related; boundary=${boundary}` },
    body: payload,
  });
  if (!response.ok) throw new Error("Unable to upload the document to Google Drive.");
  return response.json() as Promise<{ id: string; name: string; mimeType: string; size?: string }>;
}

export async function scanDriveFiles(token: string) {
  const files: Array<{ id: string; name: string; mimeType: string; modifiedTime?: string; size?: string; webViewLink?: string }> = [];
  let pageToken = "";
  do {
    const params = new URLSearchParams({ q: `trashed = false and name != '${VAULT_NAME}'`, spaces: "drive", fields: "nextPageToken,files(id,name,mimeType,modifiedTime,size,webViewLink)", pageSize: "1000" });
    if (pageToken) params.set("pageToken", pageToken);
    const response = await fetch(`${DRIVE_FILES}?${params}`, { headers: { Authorization: `Bearer ${token}` } });
    if (!response.ok) throw new Error("Unable to scan Google Drive. Please approve Drive access and try again.");
    const page = await response.json();
    files.push(...(page.files ?? []));
    pageToken = page.nextPageToken ?? "";
  } while (pageToken);
  return files;
}
