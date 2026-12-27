import { Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "@/components/layout/AppShell";
import {
  GuestOnly,
  RequireAuth,
} from "@/features/auth/components/RouteGuards";
import { LoginPage } from "@/features/auth/pages/LoginPage";
import { RegisterPage } from "@/features/auth/pages/RegisterPage";
import { CreateBriefingPage } from "@/features/briefings/pages/CreateBriefingPage";
import { PlanningListPage } from "@/features/briefings/pages/PlanningListPage";
import { ProposalReviewPage } from "@/features/briefings/pages/ProposalReviewPage";
import { HomePage } from "@/features/dashboard/pages/HomePage";
import { JobProgressPage } from "@/features/jobs/pages/JobProgressPage";

function SectionComingInTask63({ title }: { title: string }) {
  return (
    <div className="mx-auto max-w-4xl">
      <h1 className="font-display text-3xl text-[#F4F3FA]">{title}</h1>
      <p className="mt-2 text-sm text-[#938DB2]">
        Esta tela será entregue na Task 6.3 (Workspace da Trilha Congelada e
        Catálogo).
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
          <Route index element={<HomePage />} />
          <Route path="/planning" element={<PlanningListPage />} />
          <Route path="/briefings/new" element={<CreateBriefingPage />} />
          <Route
            path="/briefings/:briefingId/proposals"
            element={<ProposalReviewPage />}
          />
          <Route path="/jobs/:jobId" element={<JobProgressPage />} />

          {/* Rotas da Task 6.3 */}
          <Route
            path="/paths"
            element={<SectionComingInTask63 title="Minhas Trilhas" />}
          />
          <Route
            path="/paths/:pathId"
            element={<SectionComingInTask63 title="Workspace da Trilha" />}
          />
          <Route
            path="/performance"
            element={<SectionComingInTask63 title="Meu Desempenho" />}
          />
        </Route>
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
