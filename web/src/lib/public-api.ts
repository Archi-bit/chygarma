import { API_PATH, ApiError, readResponse } from "./api";
import type { Page } from "@/types/api";

const origin = process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8000";

export async function publicApi<T>(path: string): Promise<T> {
  return readResponse<T>(await fetch(`${origin}${API_PATH}${path}`, { cache: "no-store" }));
}

export async function publicData<T>(path: string): Promise<{ data: T | null; status: number }> {
  try {
    return { data: await publicApi<T>(path), status: 200 };
  } catch (error) {
    return { data: null, status: error instanceof ApiError ? error.status : 503 };
  }
}


export async function referenceData<T>(path: string): Promise<T[] | null> {
  const values: T[] = [];
  let page = 1;
  while (true) {
    const { data } = await publicData<Page<T>>(`${path}?page=${page}`);
    if (!data) return null;
    values.push(...data.results);
    if (!data.next) return values;
    page += 1;
  }
}
