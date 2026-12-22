const DEFAULT_API_BASE_URL = "http://localhost:8000";

export const API_BASE_URL: string = (
  import.meta.env.VITE_API_BASE_URL || DEFAULT_API_BASE_URL
).replace(/\/+$/, "");

export class ApiError extends Error {
  readonly status: number;
  readonly detail: unknown;

  constructor(status: number, message: string, detail?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

interface ValidationErrorItem {
  msg?: string;
  loc?: Array<string | number>;
}

function extractErrorMessage(payload: unknown, fallbackStatus: number): string {
  if (typeof payload === "object" && payload !== null && "detail" in payload) {
    const detail = (payload as { detail: unknown }).detail;
    if (typeof detail === "string" && detail.trim().length > 0) {
      return detail;
    }
    if (Array.isArray(detail) && detail.length > 0) {
      const messages = detail
        .map((entry: ValidationErrorItem) => entry?.msg)
        .filter((msg): msg is string => typeof msg === "string" && msg.length > 0);
      if (messages.length > 0) {
        return messages.join(" ");
      }
    }
  }
  return `Erro na requisição (HTTP ${fallbackStatus}).`;
}

export interface ApiRequestOptions {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  signal?: AbortSignal;
  headers?: Record<string, string>;
}

/**
 * Cliente HTTP central do Syllabum.
 *
 * Sempre envia `credentials: "include"` para que o navegador anexe o cookie
 * `HttpOnly` (`syllabum_session`) nas chamadas cross-origin ao FastAPI
 * (além de enviar o cabeçalho `Origin` validado pelo `CSRFOriginMiddleware`).
 */
export async function apiRequest<T>(
  path: string,
  options: ApiRequestOptions = {},
): Promise<T> {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const url = `${API_BASE_URL}${normalizedPath}`;
  const hasBody = options.body !== undefined;

  const headers: Record<string, string> = {
    Accept: "application/json",
    ...(hasBody ? { "Content-Type": "application/json" } : {}),
    ...options.headers,
  };

  let response: Response;
  try {
    response = await fetch(url, {
      method: options.method ?? "GET",
      credentials: "include",
      headers,
      body: hasBody ? JSON.stringify(options.body) : undefined,
      signal: options.signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw err;
    }
    throw new ApiError(
      0,
      "Não foi possível conectar ao servidor do Syllabum. Verifique se a API está em execução.",
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }

  const contentType = response.headers.get("content-type") ?? "";
  const isJson = contentType.includes("application/json");
  const payload = isJson ? await response.json().catch(() => null) : null;

  if (!response.ok) {
    throw new ApiError(
      response.status,
      extractErrorMessage(payload, response.status),
      payload,
    );
  }

  return payload as T;
}
