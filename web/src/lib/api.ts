import type { Messages } from "./i18n";

export const API_PATH = "/api/v1";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly body: unknown,
  ) {
    super(`API HTTP ${status}`);
  }
}

export async function readResponse<T>(response: Response): Promise<T> {
  const content = response.headers.get("content-type");
  const payload = content?.includes("json") ? await response.json() : undefined;
  if (!response.ok) throw new ApiError(response.status, payload);
  return payload as T;
}

export function queryString(params: Record<string, string | undefined>): string {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value) query.set(key, value);
  }
  return query.size ? `?${query}` : "";
}

export function errorMessage(error: unknown, t: Messages): string {
  if (!(error instanceof ApiError)) return t.error;
  if (error.status === 401 || error.status === 403) return t.forbidden;
  if (error.status === 404) return t.notFound;
  if (error.status === 409) return t.requestConflict;
  if (error.status === 429) return t.rateLimited;
  if (error.status === 400) {
    return t.badInput;
  }
  return t.error;
}
