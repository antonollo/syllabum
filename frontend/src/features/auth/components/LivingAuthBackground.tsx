import { useEffect, useRef } from "react";

interface BokehParticle {
  x: number;
  y: number;
  radius: number;
  baseAlpha: number;
  vx: number;
  vy: number;
  phase: number;
  phaseSpeed: number;
  depth: number;
  hue: "violet" | "lavender" | "ice";
}

const PARTICLE_COUNT = 34;

function createParticles(width: number, height: number): BokehParticle[] {
  const hues: Array<BokehParticle["hue"]> = [
    "lavender",
    "violet",
    "ice",
    "lavender",
  ];
  return Array.from({ length: PARTICLE_COUNT }, (_, idx) => {
    const depth = 0.25 + Math.random() * 0.75;
    const isLargeOrb = idx % 6 === 0;
    return {
      x: Math.random() * width,
      y: Math.random() * height,
      radius: isLargeOrb ? 10 + Math.random() * 14 : 1.6 + Math.random() * 4.2,
      baseAlpha: isLargeOrb
        ? 0.08 + Math.random() * 0.1
        : 0.16 + Math.random() * 0.34,
      vx: (Math.random() - 0.5) * 0.14 * depth,
      vy: (-0.06 - Math.random() * 0.14) * depth,
      phase: Math.random() * Math.PI * 2,
      phaseSpeed: 0.004 + Math.random() * 0.008,
      depth,
      hue: hues[idx % hues.length],
    };
  });
}

function particleColor(hue: BokehParticle["hue"], alpha: number): string {
  switch (hue) {
    case "violet":
      return `rgba(116, 97, 255, ${alpha.toFixed(3)})`;
    case "ice":
      return `rgba(232, 229, 255, ${alpha.toFixed(3)})`;
    case "lavender":
    default:
      return `rgba(182, 172, 255, ${alpha.toFixed(3)})`;
  }
}

/**
 * Fundo atmosférico vivo e natural para as telas de Cadastro e Login (Opção 2A).
 *
 * Camada 1: Aurora orgânica em CSS GPU-acelerada + ruído sutil anti-banding.
 * Camada 2: Micro-partículas bokeh em `<canvas>` 2D leve com flutuação senoidal
 * e paralaxe discreta ao cursor, respeitando `prefers-reduced-motion` e pausando
 * quando a aba do navegador está oculta.
 */
export function LivingAuthBackground() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const prefersReducedMotion =
      typeof window !== "undefined" &&
      typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    if (prefersReducedMotion) return;

    let ctx: CanvasRenderingContext2D | null;
    try {
      ctx = canvas.getContext("2d");
    } catch {
      return;
    }
    if (!ctx) return;

    const context = ctx;
    let width = window.innerWidth;
    let height = window.innerHeight;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);

    const resize = () => {
      width = window.innerWidth;
      height = window.innerHeight;
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;
      context.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    resize();
    const particles = createParticles(width, height);

    let pointerTargetX = 0;
    let pointerTargetY = 0;
    let pointerX = 0;
    let pointerY = 0;

    const onPointerMove = (event: PointerEvent) => {
      if (width <= 0 || height <= 0) return;
      pointerTargetX = (event.clientX / width - 0.5) * 26;
      pointerTargetY = (event.clientY / height - 0.5) * 18;
    };

    let rafId = 0;
    let running = !document.hidden;

    const renderFrame = () => {
      if (!running) return;

      context.clearRect(0, 0, width, height);

      pointerX += (pointerTargetX - pointerX) * 0.035;
      pointerY += (pointerTargetY - pointerY) * 0.035;

      for (const p of particles) {
        p.phase += p.phaseSpeed;
        p.x += p.vx + Math.sin(p.phase * 0.7) * 0.07;
        p.y += p.vy + Math.cos(p.phase * 0.5) * 0.04;

        const pad = p.radius + 36;
        if (p.y < -pad) p.y = height + pad;
        if (p.y > height + pad) p.y = -pad;
        if (p.x < -pad) p.x = width + pad;
        if (p.x > width + pad) p.x = -pad;

        const pulse = 0.65 + 0.35 * Math.sin(p.phase);
        const alpha = p.baseAlpha * pulse;
        const drawX = p.x - pointerX * p.depth;
        const drawY = p.y - pointerY * p.depth;

        const gradient = context.createRadialGradient(
          drawX,
          drawY,
          0,
          drawX,
          drawY,
          p.radius,
        );
        gradient.addColorStop(0, particleColor(p.hue, alpha));
        gradient.addColorStop(0.55, particleColor(p.hue, alpha * 0.38));
        gradient.addColorStop(1, particleColor(p.hue, 0));

        context.fillStyle = gradient;
        context.beginPath();
        context.arc(drawX, drawY, p.radius, 0, Math.PI * 2);
        context.fill();
      }

      rafId = window.requestAnimationFrame(renderFrame);
    };

    const onVisibilityChange = () => {
      if (document.hidden) {
        running = false;
        window.cancelAnimationFrame(rafId);
      } else if (!running) {
        running = true;
        rafId = window.requestAnimationFrame(renderFrame);
      }
    };

    window.addEventListener("resize", resize);
    window.addEventListener("pointermove", onPointerMove, { passive: true });
    document.addEventListener("visibilitychange", onVisibilityChange);

    if (running) {
      rafId = window.requestAnimationFrame(renderFrame);
    }

    return () => {
      running = false;
      window.cancelAnimationFrame(rafId);
      window.removeEventListener("resize", resize);
      window.removeEventListener("pointermove", onPointerMove);
      document.removeEventListener("visibilitychange", onVisibilityChange);
    };
  }, []);

  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-0 overflow-hidden bg-[#0C0B13]"
    >
      {/* Nebulosa base superior direita (índigo / violeta) */}
      <div
        className="syllabum-aurora-primary absolute -right-[14%] -top-[18%] h-[68vh] w-[62vw] rounded-full blur-[120px]"
        style={{
          background:
            "radial-gradient(circle at 40% 40%, rgba(114, 92, 255, 0.44), rgba(82, 64, 226, 0.22) 45%, transparent 74%)",
        }}
      />

      {/* Nebulosa inferior esquerda (profundidade orgânica) */}
      <div
        className="syllabum-aurora-secondary absolute -bottom-[22%] -left-[12%] h-[66vh] w-[64vw] rounded-full blur-[130px]"
        style={{
          background:
            "radial-gradient(circle at 50% 50%, rgba(82, 64, 226, 0.36), rgba(55, 40, 152, 0.18) 50%, transparent 75%)",
        }}
      />

      {/* Feixe diagonal suave atravessando o fundo como nos protótipos */}
      <div
        className="syllabum-aurora-beam absolute left-[-15%] top-[28%] h-[36vh] w-[130vw] blur-[100px]"
        style={{
          background:
            "linear-gradient(90deg, transparent 5%, rgba(139, 124, 255, 0.22) 38%, rgba(82, 64, 226, 0.28) 65%, transparent 95%)",
        }}
      />

      {/* Camada 2: partículas bokeh orgânicas */}
      <canvas ref={canvasRef} className="absolute inset-0 h-full w-full" />

      {/* Vinheta sutil para foco no card central */}
      <div
        className="absolute inset-0"
        style={{
          background:
            "radial-gradient(circle at 50% 45%, transparent 35%, rgba(8, 7, 14, 0.65) 100%)",
        }}
      />
    </div>
  );
}
