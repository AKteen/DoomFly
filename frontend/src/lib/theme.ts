export type Theme = "light" | "dark";

const KEY = "doomfly-theme";

export function readTheme(): Theme {
  const current = document.documentElement.dataset.theme;
  if (current === "light" || current === "dark") return current;
  try {
    const saved = localStorage.getItem(KEY);
    if (saved === "light" || saved === "dark") return saved;
  } catch {
    /* private mode can block storage */
  }
  return "light";
}

export function applyTheme(theme: Theme) {
  document.documentElement.dataset.theme = theme;
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.setAttribute("content", theme === "light" ? "#f4f6f8" : "#000000");
  try {
    localStorage.setItem(KEY, theme);
  } catch {
    /* private mode can block storage */
  }
}
