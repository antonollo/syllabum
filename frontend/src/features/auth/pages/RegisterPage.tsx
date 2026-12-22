import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle, ArrowRight, Eye, EyeOff, Loader2 } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router-dom";
import { z } from "zod";
import { SyllabumLogo } from "@/components/brand/SyllabumLogo";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { LivingAuthBackground } from "@/features/auth/components/LivingAuthBackground";
import { useRegisterMutation } from "@/features/auth/hooks/useAuth";
import { ApiError } from "@/lib/api-client";

const registerSchema = z
  .object({
    name: z
      .string()
      .trim()
      .min(2, "Informe um nome ou apelido com pelo menos 2 caracteres.")
      .max(120, "O nome pode ter no máximo 120 caracteres."),
    email: z
      .string()
      .trim()
      .email("Informe um endereço de e-mail válido."),
    password: z
      .string()
      .min(8, "A senha deve ter pelo menos 8 caracteres.")
      .max(128, "A senha pode ter no máximo 128 caracteres."),
    confirmPassword: z.string().min(1, "Confirme sua senha."),
  })
  .refine((data) => data.password === data.confirmPassword, {
    message: "As senhas não coincidem.",
    path: ["confirmPassword"],
  });

type RegisterFormValues = z.infer<typeof registerSchema>;

function GitHubMark() {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      className="h-4 w-4 fill-current"
    >
      <path d="M12 .5C5.65.5.5 5.65.5 12c0 5.08 3.29 9.39 7.86 10.91.57.11.78-.25.78-.55 0-.27-.01-1.17-.02-2.12-3.2.7-3.88-1.36-3.88-1.36-.52-1.33-1.28-1.69-1.28-1.69-1.05-.72.08-.7.08-.7 1.16.08 1.77 1.19 1.77 1.19 1.03 1.76 2.7 1.25 3.36.96.1-.75.4-1.25.73-1.54-2.55-.29-5.24-1.28-5.24-5.68 0-1.25.45-2.28 1.19-3.08-.12-.29-.52-1.46.11-3.05 0 0 .97-.31 3.17 1.18a11.02 11.02 0 0 1 5.78 0c2.2-1.49 3.17-1.18 3.17-1.18.63 1.59.23 2.76.11 3.05.74.8 1.19 1.83 1.19 3.08 0 4.41-2.69 5.39-5.26 5.67.41.36.78 1.07.78 2.15 0 1.55-.01 2.8-.01 3.18 0 .31.21.67.79.55A11.51 11.51 0 0 0 23.5 12C23.5 5.65 18.35.5 12 .5Z" />
    </svg>
  );
}

export function RegisterPage() {
  const navigate = useNavigate();
  const registerMutation = useRegisterMutation();
  const [showPassword, setShowPassword] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<RegisterFormValues>({
    resolver: zodResolver(registerSchema),
    defaultValues: {
      name: "",
      email: "",
      password: "",
      confirmPassword: "",
    },
  });

  const onSubmit = async (values: RegisterFormValues) => {
    try {
      await registerMutation.mutateAsync({
        name: values.name,
        email: values.email,
        password: values.password,
      });
      navigate("/", { replace: true });
    } catch {
      // Erro exibido via `registerMutation.error`
    }
  };

  const apiErrorMessage =
    registerMutation.error instanceof ApiError
      ? registerMutation.error.message
      : registerMutation.error instanceof Error
        ? registerMutation.error.message
        : null;

  return (
    <main className="relative flex min-h-screen items-center justify-center px-4 py-10">
      <LivingAuthBackground />

      <section
        aria-labelledby="register-heading"
        className="w-full max-w-[490px] overflow-hidden rounded-2xl border border-[#6A6292]/40 bg-[#14131E]/86 shadow-[0_28px_80px_-24px_rgba(0,0,0,0.85)] backdrop-blur-xl relative z-10"
      >
        {/* Header da marca idêntico ao protótipo 01-Cadastro */}
        <div className="flex items-center justify-center border-b border-[#6A6292]/25 py-5">
          <SyllabumLogo size="md" />
        </div>

        <div className="px-7 pb-8 pt-7 sm:px-9">
          <div className="text-center">
            <h1
              id="register-heading"
              className="font-display text-[32px] leading-tight text-[#F4F3FA]"
            >
              Criar sua conta
            </h1>
            <p className="mt-2 text-xs text-[#938DB2] sm:text-[13px]">
              Explore aprendizado prático, desbrave a Tecnologia,{" "}
              <span className="font-medium text-[#D8D4FE]">gratuitamente.</span>
            </p>
          </div>

          {/* Botão GitHub OAuth reservado para v2 / pós-MVP (Opção 1B) */}
          <div className="mt-6">
            <Tooltip>
              <TooltipTrigger asChild>
                <span className="block w-full" tabIndex={0}>
                  <Button
                    type="button"
                    variant="outline"
                    disabled
                    className="h-10 w-full justify-center gap-2.5 border-[#6A6292]/35 bg-[#191726]/60 text-[#C8C3E2] opacity-70"
                  >
                    <GitHubMark />
                    <span>Cadastrar com GitHub</span>
                    <Badge variant="soon" className="ml-1 text-[10px]">
                      Em breve · v2
                    </Badge>
                  </Button>
                </span>
              </TooltipTrigger>
              <TooltipContent>
                Autenticação social via GitHub planejada para o pós-MVP.
              </TooltipContent>
            </Tooltip>
          </div>

          <div className="my-5 flex items-center gap-3">
            <span className="h-px flex-1 bg-[#6A6292]/25" />
            <span className="text-[11px] text-[#7D779C]">
              ou preencha seus dados
            </span>
            <span className="h-px flex-1 bg-[#6A6292]/25" />
          </div>

          {apiErrorMessage && (
            <div
              role="alert"
              className="mb-4 flex items-start gap-2.5 rounded-lg border border-red-500/40 bg-red-500/12 px-3.5 py-2.5 text-xs text-red-200"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" />
              <span>{apiErrorMessage}</span>
            </div>
          )}

          <form
            onSubmit={handleSubmit(onSubmit)}
            noValidate
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <Label htmlFor="register-name">Apelido</Label>
              <Input
                id="register-name"
                type="text"
                autoComplete="name"
                placeholder="Ex.: antonollo"
                aria-invalid={Boolean(errors.name)}
                {...register("name")}
              />
              {errors.name && (
                <p className="text-xs text-red-300">{errors.name.message}</p>
              )}
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="register-email">E-mail</Label>
              <Input
                id="register-email"
                type="email"
                autoComplete="email"
                placeholder="seu@email.com"
                aria-invalid={Boolean(errors.email)}
                {...register("email")}
              />
              {errors.email && (
                <p className="text-xs text-red-300">{errors.email.message}</p>
              )}
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="register-password">Senha</Label>
                <div className="relative">
                  <Input
                    id="register-password"
                    type={showPassword ? "text" : "password"}
                    autoComplete="new-password"
                    placeholder="••••••••"
                    className="pr-9"
                    aria-invalid={Boolean(errors.password)}
                    {...register("password")}
                  />
                  <button
                    type="button"
                    aria-label={showPassword ? "Ocultar senha" : "Mostrar senha"}
                    onClick={() => setShowPassword((prev) => !prev)}
                    className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[#7B749C] transition-colors hover:text-[#D8D4FE]"
                  >
                    {showPassword ? (
                      <EyeOff className="h-4 w-4" />
                    ) : (
                      <Eye className="h-4 w-4" />
                    )}
                  </button>
                </div>
                {errors.password && (
                  <p className="text-xs text-red-300">
                    {errors.password.message}
                  </p>
                )}
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="register-confirm-password">
                  Confirmar Senha
                </Label>
                <Input
                  id="register-confirm-password"
                  type={showPassword ? "text" : "password"}
                  autoComplete="new-password"
                  placeholder="••••••••"
                  aria-invalid={Boolean(errors.confirmPassword)}
                  {...register("confirmPassword")}
                />
                {errors.confirmPassword && (
                  <p className="text-xs text-red-300">
                    {errors.confirmPassword.message}
                  </p>
                )}
              </div>
            </div>

            <p className="text-[11px] text-[#6E688E]">
              Mínimo de 8 caracteres. Sua sessão será protegida por cookie
              HttpOnly no servidor.
            </p>

            <Button
              type="submit"
              size="lg"
              disabled={registerMutation.isPending}
              className="mt-2 w-full"
            >
              {registerMutation.isPending ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span>Criando sua conta...</span>
                </>
              ) : (
                <>
                  <span>Criar Conta e começar a descobrir</span>
                  <ArrowRight className="h-4 w-4" />
                </>
              )}
            </Button>
          </form>

          <p className="mt-6 text-center text-xs text-[#938DB2]">
            Já possui uma conta?{" "}
            <Link
              to="/login"
              className="font-medium text-[#8B7CFF] transition-colors hover:text-[#D8D4FE] hover:underline"
            >
              Entrar agora
            </Link>
          </p>
        </div>
      </section>
    </main>
  );
}
