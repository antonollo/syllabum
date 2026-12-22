import { Sparkles } from "lucide-react";
import { Link, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  GuestOnly,
  RequireAuth,
} from "@/features/auth/components/RouteGuards";
import { useCurrentUser } from "@/features/auth/hooks/useAuth";
import { LoginPage } from "@/features/auth/pages/LoginPage";
import { RegisterPage } from "@/features/auth/pages/RegisterPage";

function AuthenticatedHomePlaceholder() {
  const { data: user } = useCurrentUser();
  const firstName = user?.name.split(/\s+/)[0] || "Estudante";

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <h1 className="font-display text-4xl tracking-tight text-[#F4F3FA]">
          Olá, {firstName}!
        </h1>
        <p className="mt-1.5 text-sm text-[#938DB2]">
          O que podemos descobrir juntos hoje?
        </p>
      </div>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between gap-4">
          <div className="space-y-1">
            <CardTitle className="flex items-center gap-2 text-base">
              <Sparkles className="h-4 w-4 text-[#8B7CFF]" />
              <span>Sessão autenticada ativa</span>
            </CardTitle>
            <p className="text-xs text-[#938DB2]">
              Conectado como <span className="text-[#D8D4FE]">{user?.email}</span>.
              As telas de Briefing, Propostas e Execução entram nas Tasks 6.2 e 6.3.
            </p>
          </div>
          <Badge variant="new">Ativo</Badge>
        </CardHeader>
        <CardContent>
          <Button asChild size="sm">
            <Link to="/briefings/new">Iniciar novo Briefing</Link>
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}

function SectionComingInNextTask({ title }: { title: string }) {
  return (
    <div className="mx-auto max-w-4xl">
      <h1 className="font-display text-3xl text-[#F4F3FA]">{title}</h1>
      <p className="mt-2 text-sm text-[#938DB2]">
        Esta área será preenchida na próxima tarefa da Fase 6.
      </p>
    </div>
  );
}

export function AppRoutes() {
  return (
    <Routes>
      {/* Rotas públicas (redirecionam se já autenticado) */}
      <Route element={<GuestOnly />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
      </Route>

      {/* Rotas privadas (exigem sessão HttpOnly válida) */}
      <Route element={<RequireAuth />}>
        <Route element={<AppShell />}>
          <Route index element={<AuthenticatedHomePlaceholder />} />
          <Route
            path="/paths"
            element={<SectionComingInNextTask title="Minhas Trilhas" />}
          />
          <Route
            path="/planning"
            element={<SectionComingInNextTask title="Em Planejamento" />}
          />
          <Route
            path="/performance"
            element={<SectionComingInNextTask title="Meu Desempenho" />}
          />
          <Route
            path="/briefings/new"
            element={<SectionComingInNextTask title="Novo Briefing" />}
          />
        </Route>
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
