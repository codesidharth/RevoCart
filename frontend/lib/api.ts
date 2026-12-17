/**
 * THE ONE Axios client for the whole frontend (owned by Sidharth).
 * Everyone imports `api` from here - never create your own axios instance.
 *
 *   import { api } from "@/lib/api";
 *   const { data } = await api.get<Product[]>("/api/products/");
 *
 * What it does for you automatically:
 *  1. Adds  Authorization: Bearer <access token>  to every request.
 *  2. On a 401, calls /api/auth/token/refresh/ (the HttpOnly cookie is sent by the browser),
 *     stores the new access token, and replays the failed request - once, even if many
 *     requests fail at the same time.
 *  3. On a 403 with code "kyc_required", opens the KYC modal (via onKycRequired handler).
 */
import axios, { AxiosError, type InternalAxiosRequestConfig } from "axios";

import type { ApiErrorBody } from "@/lib/types";

const BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

// Access token lives only in memory (not localStorage) -> safer against XSS.
let accessToken: string | null = null;
export const tokenStore = {
  get: () => accessToken,
  set: (t: string | null) => {
    accessToken = t;
  },
};

// Handlers registered by the auth store (avoids a circular import).
type Handlers = { onSessionExpired?: () => void; onKycRequired?: () => void };
const handlers: Handlers = {};
export function registerApiHandlers(h: Handlers) {
  Object.assign(handlers, h);
}

export const api = axios.create({
  baseURL: BASE_URL,
  withCredentials: true, // needed so the browser sends the refresh cookie
  headers: { Accept: "application/json" },
});

api.interceptors.request.use((config) => {
  if (accessToken) config.headers.Authorization = `Bearer ${accessToken}`;
  return config;
});

// ---- refresh logic (single-flight) ----------------------------------------
let refreshPromise: Promise<string> | null = null;

async function refreshAccessToken(): Promise<string> {
  if (!refreshPromise) {
    refreshPromise = axios
      .post<{ access: string }>(`${BASE_URL}/api/auth/token/refresh/`, null, { withCredentials: true })
      .then((res) => {
        accessToken = res.data.access;
        return res.data.access;
      })
      .finally(() => {
        refreshPromise = null;
      });
  }
  return refreshPromise;
}

type RetriableConfig = InternalAxiosRequestConfig & { _retried?: boolean };
const AUTH_URLS = ["/api/auth/token/", "/api/auth/token/refresh/", "/api/auth/register/", "/api/auth/verify-otp/"];

api.interceptors.response.use(
  (res) => res,
  async (error: AxiosError<ApiErrorBody>) => {
    const original = error.config as RetriableConfig | undefined;
    const status = error.response?.status;

    if (status === 401 && original && !original._retried && !AUTH_URLS.some((u) => original.url?.endsWith(u))) {
      original._retried = true;
      try {
        await refreshAccessToken();
        return api(original);
      } catch {
        accessToken = null;
        handlers.onSessionExpired?.();
      }
    }

    if (status === 403 && error.response?.data?.code === "kyc_required") {
      handlers.onKycRequired?.();
    }
    return Promise.reject(error);
  },
);

/** Turn any API error into a readable sentence for toasts / form errors. */
export function getErrorMessage(err: unknown, fallback = "Something went wrong. Please try again."): string {
  if (axios.isAxiosError<ApiErrorBody>(err)) {
    const data = err.response?.data;
    if (err.response?.status === 429) return "Too many attempts. Please wait a minute and try again.";
    if (data?.detail) return String(data.detail);
    if (data && typeof data === "object") {
      const first = Object.values(data).flat()[0];
      if (typeof first === "string") return first;
    }
    if (!err.response) return "Cannot reach the server. Is the backend running?";
  }
  return fallback;
}

/** Extract Django REST Framework field validation errors. */
export function getFieldErrors(err: unknown): Record<string, string> {
  if (!axios.isAxiosError(err)) return {};

  const data = err.response?.data;
  if (!data || typeof data !== "object" || Array.isArray(data)) return {};

  const fields: Record<string, string> = {};

  for (const [key, value] of Object.entries(data)) {
    if (Array.isArray(value) && typeof value[0] === "string") {
      fields[key] = value[0];
    } else if (typeof value === "string") {
      fields[key] = value;
    }
  }

  return fields;
}
