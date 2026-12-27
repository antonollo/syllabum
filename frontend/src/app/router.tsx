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
import { PerformancePage } from "@/features/dashboard/pages/PerformancePage";
import { JobProgressPage } from "@/features/jobs/pages/JobProgressPage";
import { MyPathsPage } from "@/features/learning-paths/pages/MyPathsPage";
import { TopicWorkspacePage } from "@/features/learning-paths/pages/TopicWorkspacePage";
import { TrackHubPage } from "@/features/learning-paths/pages/TrackHubPage";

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
          <Route path="/paths" element={<MyPathsPage />} />
          <Route path="/paths/:pathId" element={<TrackHubPage />} />
          <Route path="/performance" element={<PerformancePage />} />
        </Route>

        {/* Workspace denso: rail lateral recolhido + sidebar contextual da trilha */}
        <Route element={<AppShell defaultCollapsed fullBleed />}>
          <Route
            path="/paths/:pathId/items/:itemId"
            element={<TopicWorkspacePage />}
          />
        </Route>
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
