import { ApiError, apiRequest } from "@/lib/api-client";
import type { LoginRequest, RegisterRequest, UserPublic } from "@/lib/types";

export const authQueryKeys = {
  me: ["auth", "me"] as const,
};

/**
 * Consulta o perfil da sessão atual (`GET /api/v1/auth/me`).
 * Retorna `null` quando o servidor responde `401` (visitante não autenticado).
 */
export async function fetchCurrentUser(): Promise<UserPublic | null> {
  try {
    return await apiRequest<UserPublic>("/api/v1/auth/me");
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      return null;
    }
    throw error;
  }
}

export function loginUser(payload: LoginRequest): Promise<UserPublic> {
  return apiRequest<UserPublic>("/api/v1/auth/login", {
    method: "POST",
    body: payload,
  });
}

export function registerUser(payload: RegisterRequest): Promise<UserPublic> {
  return apiRequest<UserPublic>("/api/v1/auth/register", {
    method: "POST",
    body: payload,
  });
}

export function logoutUser(): Promise<void> {
  return apiRequest<void>("/api/v1/auth/logout", {
    method: "POST",
  });
}
