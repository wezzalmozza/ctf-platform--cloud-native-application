import { type ReactNode, useEffect, useState } from "react";

export function Glitch({ children }: { children: string }) {
  return (
    <span className="glitch" data-text={children}>
      {children}
    </span>
  );
}

export function PageTitle({ command, children }: { command: string; children: ReactNode }) {
  return (
    <div className="animate-rise mb-8">
      <p className="mb-2 text-sm text-muted">
        <span className="text-neon">root@ctf</span>:~$ {command}
        <span className="animate-blink text-neon">▊</span>
      </p>
      <h1>{children}</h1>
    </div>
  );
}

export function Loading() {
  return (
    <p role="status" className="text-neon">
      Decrypting<span className="animate-blink">▊</span>
    </p>
  );
}

export function ErrorText({ children }: { children?: ReactNode }) {
  return children ? (
    <p role="alert" className="animate-shake mt-3 text-sm text-amber">
      ⚠ {children}
    </p>
  ) : null;
}

/** Counts up to the value the first time, and after each change. */
export function Counter({ value }: { value: number }) {
  const [shown, setShown] = useState(0);
  useEffect(() => {
    if (shown === value) return;
    const step = Math.max(1, Math.ceil(Math.abs(value - shown) / 8));
    const timer = window.setTimeout(
      () => setShown(shown < value ? Math.min(value, shown + step) : Math.max(value, shown - step)),
      35,
    );
    return () => window.clearTimeout(timer);
  }, [shown, value]);
  return <>{shown}</>;
}

/** Types the lines one after the other, like a terminal. */
export function Typewriter({ lines }: { lines: string[] }) {
  const text = lines.join("\n");
  const [length, setLength] = useState(() =>
    window.matchMedia("(prefers-reduced-motion: reduce)").matches ? text.length : 0,
  );
  useEffect(() => {
    if (length >= text.length) return;
    const timer = window.setTimeout(() => setLength(length + 1), text[length] === "\n" ? 260 : 22);
    return () => window.clearTimeout(timer);
  }, [length, text]);
  return (
    <p className="min-h-24 text-left text-sm whitespace-pre-wrap text-neon">
      <span className="sr-only">{text}</span>
      <span aria-hidden>
        {text.slice(0, length)}
        <span className="animate-blink">▊</span>
      </span>
    </p>
  );
}
