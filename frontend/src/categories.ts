/** Display order of the categories. Their colours are in index.css ([data-category]). */
export const CATEGORIES: Record<string, { label: string; icon: string; tagline: string }> = {
  web: { label: "Web", icon: "</>", tagline: "Bend websites to your will" },
  crypto: { label: "Crypto", icon: "⚿", tagline: "Break what was meant to stay secret" },
  osint: { label: "OSINT", icon: "◎", tagline: "Everything leaves a public trace" },
  forensics: { label: "Forensics", icon: "⌕", tagline: "Make the evidence speak" },
  pwn: { label: "Pwn", icon: "☠", tagline: "Take control of the program" },
  reverse: { label: "Reverse", icon: "⟲", tagline: "Understand it without the source" },
  misc: { label: "Misc", icon: "✦", tagline: "Everything else" },
};

export const DIFFICULTIES = ["easy", "medium", "hard"];

export const categoryOf = (name: string) => CATEGORIES[name] ?? { label: name, icon: "?", tagline: "" };
