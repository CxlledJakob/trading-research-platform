/** HTTP client for the local research API. Amounts stay strings. */

const DEFAULT_API_BASE = "http://127.0.0.1:8000";

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export function apiBase(): string {
  const configured = import.meta.env.VITE_API_BASE?.trim();
  const base = configured ? configured : DEFAULT_API_BASE;
  return base.replace(/\/$/, "");
}

export async function apiGet<T>(path: string): Promise<T> {
  return apiSend<T>(path, { method: "GET" });
}

export async function apiPost<T>(path: string, body: unknown): Promise<T> {
  return apiSend<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export async function apiDelete<T>(path: string): Promise<T> {
  return apiSend<T>(path, { method: "DELETE" });
}

export async function apiPut<T>(path: string, body: unknown): Promise<T> {
  return apiSend<T>(path, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export function getHealth(): Promise<{ status: string }> {
  return apiGet("/health");
}

async function apiSend<T>(path: string, init: RequestInit): Promise<T> {
  const response = await fetch(`${apiBase()}${path}`, {
    ...init,
    headers: {
      Accept: "application/json",
      ...init.headers,
    },
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new ApiError(response.status, detail || response.statusText);
  }
  return (await response.json()) as T;
}
