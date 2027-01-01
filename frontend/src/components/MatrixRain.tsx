import { useEffect, useRef } from "react";

const GLYPHS = "アイウエオカキクケコサシスセソタチツテト0123456789ABCDEF{}<>/$#";
const SIZE = 16;
const FRAME_MS = 70;

/** Falling characters behind the page. Still for people who prefer less motion. */
export function MatrixRain() {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current!;
    const context = canvas.getContext("2d")!;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    let drops: number[] = [];
    let frame = 0;
    let last = 0;

    const draw = () => {
      // Erases a little of the previous frames, which leaves the trails.
      context.globalCompositeOperation = "destination-out";
      context.fillStyle = "rgb(0 0 0 / 0.09)";
      context.fillRect(0, 0, canvas.width, canvas.height);
      context.globalCompositeOperation = "source-over";
      context.font = `${SIZE}px monospace`;
      drops.forEach((y, column) => {
        const glyph = GLYPHS[Math.floor(Math.random() * GLYPHS.length)];
        context.fillStyle = Math.random() > 0.96 ? "#d6ffe6" : "#39ff88";
        context.fillText(glyph, column * SIZE, y * SIZE);
        const finished = y * SIZE > canvas.height && Math.random() > 0.97;
        drops[column] = finished ? 0 : y + 1;
      });
    };
    const loop = (time: number) => {
      if (time - last > FRAME_MS) {
        last = time;
        draw();
      }
      frame = requestAnimationFrame(loop); // paused by the browser in hidden tabs
    };
    const start = () => {
      cancelAnimationFrame(frame);
      canvas.width = window.innerWidth;
      canvas.height = window.innerHeight;
      const rows = canvas.height / SIZE;
      drops = Array.from({ length: Math.ceil(canvas.width / SIZE) }, () =>
        Math.floor(Math.random() * rows * 2 - rows),
      );
      if (reduced.matches) for (let i = 0; i < 60; i++) draw();
      else frame = requestAnimationFrame(loop);
    };

    start();
    window.addEventListener("resize", start);
    reduced.addEventListener("change", start);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("resize", start);
      reduced.removeEventListener("change", start);
    };
  }, []);

  return (
    <canvas ref={ref} aria-hidden className="pointer-events-none fixed inset-0 -z-10 opacity-[0.13]" />
  );
}
