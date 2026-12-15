import type { Company, DocumentDetail, DocumentList, Tab, UploadResult, User } from "../types";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, { credentials: "same-origin", ...init });
  if (!res.ok) {
    let detail = `Erro ${res.status}`;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      /* resposta sem JSON */
    }
    throw new ApiError(res.status, detail);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

const json = (body: unknown): RequestInit => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const api = {
  me: () => request<User>("/api/auth/me"),
  login: (email: string, password: string) => request<User>("/api/auth/login", json({ email, password })),
  logout: () => request<void>("/api/auth/logout", { method: "POST" }),
  company: () => request<Company>("/api/empresa"),
  documents: (aba: Tab, q: string) =>
    request<DocumentList>(`/api/documents?${new URLSearchParams({ aba, q })}`),
  document: (id: string) => request<DocumentDetail>(`/api/documents/${id}`),
  upload: (files: File[]) => {
    const form = new FormData();
    files.forEach((f) => form.append("files", f));
    return request<UploadResult>("/api/documents", { method: "POST", body: form });
  },
  discard: (id: string, motivo: string) => request<DocumentDetail>(`/api/documents/${id}/descartar`, json({ motivo })),
  reprocess: (id: string) => request<DocumentDetail>(`/api/documents/${id}/reprocessar`, { method: "POST" }),
  fileUrl: (id: string) => `/api/documents/${id}/arquivo`,
  pageUrl: (id: string, page: number) => `/api/documents/${id}/paginas/${page}`,
  patchField: (id: string, nome: string, valor: string) =>
    request<DocumentDetail>(`/api/documents/${id}/campos/${nome}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ valor }),
    }),
  approve: (id: string) => request<DocumentDetail>(`/api/documents/${id}/aprovar`, { method: "POST" }),
};
