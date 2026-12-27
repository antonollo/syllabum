import {
  Compass,
  FileClock,
  Home,
  LogOut,
  MoreHorizontal,
  PanelLeftClose,
  PanelLeftOpen,
  Plus,
  Star,
} from "lucide-react";
import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import { SyllabumLogo } from "@/components/brand/SyllabumLogo";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { useCurrentUser, useLogoutMutation } from "@/features/auth/hooks/useAuth";
import { useBriefings } from "@/features/briefings/hooks/useBriefings";
import { cn } from "@/lib/utils";

interface NavItem {
  to: string;
  label: string;
  icon: typeof Home;
  end?: boolean;
  badgeCount?: number;
}

export interface AppShellProps {
  /** Permite que telas densas (ex.: Workspace de estudo) recolham a sidebar principal por padrão. */
  defaultCollapsed?: boolean;
  /** Remove o padding padrão da área `<main>` para workspaces com sidebar secundária. */
  fullBleed?: boolean;
  planningCount?: number;
}

function getInitials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "S";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

export function AppShell({
  defaultCollapsed = false,
  fullBleed = false,
  planningCount,
}: AppShellProps) {
  const [collapsed, setCollapsed] = useState(defaultCollapsed);
  const navigate = useNavigate();
  const { data: user } = useCurrentUser();
  const { data: briefings } = useBriefings();
  const logoutMutation = useLogoutMutation();
  const resolvedPlanningCount =
    planningCount ??
    briefings?.filter((briefing) => briefing.status === "PLANNING").length;

  // Atalho de teclado `C` para criar nova trilha (ignorado dentro de inputs/textareas)
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (
        event.key.toLowerCase() !== "c" ||
        event.metaKey ||
        event.ctrlKey ||
        event.altKey
      ) {
        return;
      }
      const target = event.target as HTMLElement | null;
      if (
        target &&
        (target.tagName === "INPUT" ||
          target.tagName === "TEXTAREA" ||
          target.isContentEditable)
      ) {
        return;
      }
      event.preventDefault();
      navigate("/briefings/new");
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [navigate]);

  const handleLogout = async () => {
    try {
      await logoutMutation.mutateAsync();
    } finally {
      navigate("/login", { replace: true });
    }
  };

  const navItems: NavItem[] = [
    { to: "/", label: "Início", icon: Home, end: true },
    { to: "/paths", label: "Minhas Trilhas", icon: Compass },
    {
      to: "/planning",
      label: "Em Planejamento",
      icon: FileClock,
      badgeCount: resolvedPlanningCount,
    },
    { to: "/performance", label: "Meu Desempenho", icon: Star },
  ];

  return (
    <div className="flex min-h-screen bg-[#0C0B13] text-[#F4F3FA]">
      {/* Sidebar principal (Montserrat conforme ui_spec.md) */}
      <aside
        aria-label="Navegação principal"
        className={cn(
          "sticky top-0 flex h-screen shrink-0 flex-col border-r border-[#6A6292]/25 bg-[#100F1A] font-sidebar transition-[width] duration-200",
          collapsed ? "w-[74px]" : "w-[252px]",
        )}
      >
        {/* Topo: Logo + Toggle */}
        <div
          className={cn(
            "flex items-center px-4 py-5",
            collapsed ? "flex-col gap-3" : "justify-between",
          )}
        >
          <Link
            to="/"
            aria-label="Ir para o início do Syllabum"
            className="focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8B7CFF] rounded-lg"
          >
            <SyllabumLogo compact={collapsed} size="sm" />
          </Link>

          <Tooltip>
            <TooltipTrigger asChild>
              <Button
                type="button"
                variant="ghost"
                size="icon"
                aria-label={collapsed ? "Expandir barra lateral" : "Recolher barra lateral"}
                onClick={() => setCollapsed((prev) => !prev)}
                className="h-8 w-8 text-[#8D87AB] hover:text-[#D8D4FE]"
              >
                {collapsed ? (
                  <PanelLeftOpen className="h-4 w-4" />
                ) : (
                  <PanelLeftClose className="h-4 w-4" />
                )}
              </Button>
            </TooltipTrigger>
            <TooltipContent side="right">
              {collapsed ? "Expandir menu" : "Recolher menu"}
            </TooltipContent>
          </Tooltip>
        </div>

        {/* CTA + Nova Trilha */}
        <div className="px-3 pb-4">
          {collapsed ? (
            <Tooltip>
              <TooltipTrigger asChild>
                <Button
                  asChild
                  size="icon"
                  className="mx-auto flex h-10 w-10 rounded-xl"
                >
                  <Link to="/briefings/new" aria-label="Nova Trilha">
                    <Plus className="h-5 w-5" />
                  </Link>
                </Button>
              </TooltipTrigger>
              <TooltipContent side="right">Nova Trilha (C)</TooltipContent>
            </Tooltip>
          ) : (
            <Button
              asChild
              className="h-10 w-full justify-between rounded-xl px-3.5 text-[13px] font-semibold"
            >
              <Link to="/briefings/new">
                <span className="inline-flex items-center gap-2">
                  <Plus className="h-4 w-4" />
                  <span>Nova Trilha</span>
                </span>
                <kbd className="rounded border border-white/25 bg-white/10 px-1.5 py-0.5 text-[10px] font-medium text-white/90">
                  C
                </kbd>
              </Link>
            </Button>
          )}
        </div>

        {/* Links de navegação */}
        <nav className="flex-1 space-y-1 overflow-y-auto px-3">
          {navItems.map((item) => {
            const Icon = item.icon;
            const link = (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  cn(
                    "group flex items-center rounded-xl text-[13px] font-medium transition-colors",
                    collapsed
                      ? "justify-center p-2.5"
                      : "justify-between px-3 py-2.5",
                    isActive
                      ? "border border-[#6A6292]/40 bg-[#1A182B] text-[#D8D4FE] shadow-[inset_0_1px_0_rgba(255,255,255,0.04)]"
                      : "border border-transparent text-[#9D97BC] hover:bg-[#171525] hover:text-[#F4F3FA]",
                  )
                }
              >
                <span className="inline-flex items-center gap-3">
                  <Icon className="h-4 w-4 shrink-0" />
                  {!collapsed && <span>{item.label}</span>}
                </span>
                {!collapsed &&
                  typeof item.badgeCount === "number" &&
                  item.badgeCount > 0 && (
                    <span className="rounded-md bg-[#5240E2]/30 px-1.5 py-0.5 text-[10px] font-semibold text-[#D8D4FE]">
                      {item.badgeCount}
                    </span>
                  )}
              </NavLink>
            );

            if (!collapsed) return link;

            return (
              <Tooltip key={item.to}>
                <TooltipTrigger asChild>{link}</TooltipTrigger>
                <TooltipContent side="right">{item.label}</TooltipContent>
              </Tooltip>
            );
          })}
        </nav>

        {/* Rodapé da Sidebar: Usuário autenticado + Logout */}
        <div className="border-t border-[#6A6292]/20 p-3">
          {user && (
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <button
                  type="button"
                  aria-label="Menu da conta"
                  className={cn(
                    "flex w-full items-center rounded-xl p-2 text-left transition-colors hover:bg-[#19172A] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8B7CFF]",
                    collapsed ? "justify-center" : "gap-2.5",
                  )}
                >
                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-[#8B7CFF]/45 bg-gradient-to-br from-[#5240E2] to-[#8B7CFF] text-xs font-semibold text-white">
                    {getInitials(user.name)}
                  </div>
                  {!collapsed && (
                    <>
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-xs font-semibold text-[#F4F3FA]">
                          {user.name}
                        </p>
                        <p className="truncate text-[11px] text-[#7D779C]">
                          {user.email}
                        </p>
                      </div>
                      <MoreHorizontal className="h-4 w-4 shrink-0 text-[#7D779C]" />
                    </>
                  )}
                </button>
              </DropdownMenuTrigger>
              <DropdownMenuContent
                side={collapsed ? "right" : "top"}
                align="start"
                className="w-56"
              >
                <div className="px-2.5 py-1.5">
                  <p className="truncate text-xs font-semibold text-[#F4F3FA]">
                    {user.name}
                  </p>
                  <p className="truncate text-[11px] text-[#8D87AB]">
                    {user.email}
                  </p>
                </div>
                <DropdownMenuSeparator />
                <DropdownMenuItem
                  onSelect={handleLogout}
                  disabled={logoutMutation.isPending}
                  className="text-red-300 focus:bg-red-500/15 focus:text-red-200"
                >
                  <LogOut className="h-4 w-4" />
                  <span>
                    {logoutMutation.isPending ? "Saindo..." : "Sair da conta"}
                  </span>
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          )}
        </div>
      </aside>

      {/* Área principal */}
      <div className="flex min-w-0 flex-1 flex-col">
        <main className={cn("flex-1", !fullBleed && "px-6 py-7 lg:px-10")}>
          <Outlet />
        </main>

        {!fullBleed && (
          <footer className="border-t border-[#6A6292]/15 px-6 py-4 text-[11px] text-[#5B5578] lg:px-10">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <span>Syllabum · Plataforma de Trilhas Práticas (Fase 1 MVP)</span>
              <span>Sessão protegida via cookie HttpOnly</span>
            </div>
          </footer>
        )}
      </div>
    </div>
  );
}
