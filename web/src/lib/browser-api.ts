import { API_PATH, readResponse } from "./api";

export async function browserApi<T>(
  path: string,
  method = "GET",
  data?: object,
  signal?: AbortSignal,
): Promise<T> {
  const headers = new Headers({ Accept: "application/json" });
  if (method !== "GET") {
    const csrf = await readResponse<{ csrf_token: string }>(
      await fetch(`${API_PATH}/auth/csrf/`, { credentials: "same-origin", cache: "no-store", signal }),
    );
    headers.set("X-CSRFToken", csrf.csrf_token);
    if (data && !(data instanceof FormData)) headers.set("Content-Type", "application/json");
  }
  return readResponse<T>(await fetch(`${API_PATH}${path}`, {
    method,
    headers,
    credentials: "same-origin",
    cache: "no-store",
    body: data instanceof FormData ? data : data ? JSON.stringify(data) : undefined,
    signal,
  }));
}
