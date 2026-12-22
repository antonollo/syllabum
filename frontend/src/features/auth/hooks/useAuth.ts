import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  authQueryKeys,
  fetchCurrentUser,
  loginUser,
  logoutUser,
  registerUser,
} from "@/features/auth/api/auth-api";
import type { LoginRequest, RegisterRequest, UserPublic } from "@/lib/types";

export function useCurrentUser() {
  return useQuery<UserPublic | null>({
    queryKey: authQueryKeys.me,
    queryFn: fetchCurrentUser,
    retry: false,
    staleTime: 5 * 60 * 1000,
    refetchOnWindowFocus: false,
  });
}

export function useLoginMutation() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (payload: LoginRequest) => loginUser(payload),
    onSuccess: (user) => {
      queryClient.setQueryData(authQueryKeys.me, user);
    },
  });
}

export function useRegisterMutation() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (payload: RegisterRequest) => registerUser(payload),
    onSuccess: (user) => {
      queryClient.setQueryData(authQueryKeys.me, user);
    },
  });
}

export function useLogoutMutation() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: logoutUser,
    onSuccess: () => {
      queryClient.setQueryData(authQueryKeys.me, null);
      queryClient.removeQueries({
        predicate: (query) => query.queryKey[0] !== "auth",
      });
    },
  });
}
