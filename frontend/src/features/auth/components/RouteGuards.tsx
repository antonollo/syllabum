import { Loader2 } from "lucide-react";
import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useCurrentUser } from "@/features/auth/hooks/useAuth";

function FullscreenSessionLoader() {
  return (
    <div
      role="status"
      aria-label="Verificando sessão"
      className="flex min-h-screen flex-col items-center justify-center gap-3 bg-[#0C0B13] text-[#938DB2]"
    >
      <Loader2 className="h-6 w-6 animate-spin text-[#8B7CFF]" />
      <p className="text-xs tracking-wide">Verificando sua sessão...</p>
    </div>
  );
}

/**
 * Guarda de rotas privadas: bloqueia acesso anônimo e redireciona para `/login`
 * preservando a rota de destino em `location.state.from`.
 */
export function RequireAuth() {
  const location = useLocation();
  const { data: user, isPending } = useCurrentUser();

  if (isPending) {
    return <FullscreenSessionLoader />;
  }

  if (!user) {
    return <Navigate to="/login" replace state={{ from: location }} />;
  }

  return <Outlet />;
}

/**
 * Guarda de rotas públicas de autenticação: redireciona usuários já logados
 * de volta para a página de origem ou para o Início (`/`).
 */
export function GuestOnly() {
  const location = useLocation();
  const { data: user, isPending } = useCurrentUser();

  if (isPending) {
    return <FullscreenSessionLoader />;
  }

  if (user) {
    const state = location.state as { from?: { pathname?: string } } | null;
    const redirectTo = state?.from?.pathname || "/";
    return <Navigate to={redirectTo} replace />;
  }

  return <Outlet />;
}
