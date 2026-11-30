import { useCallback, useEffect, useState } from "react";

const STORAGE_KEY = "ws-theme";

function readTheme() {
  try {
    const saved = window.localStorage.getItem(STORAGE_KEY);
    if (saved === "dark" || saved === "light") return saved;
  } catch {
    /* storage can be blocked; fall back to light */
  }
  return "light";
}

/** Applies the saved theme to <html data-theme> before first paint of the app shell. */
export function applySavedTheme() {
  if (typeof document === "undefined") return;
  document.documentElement.dataset.theme = readTheme();
}

/** Light is the default; dark is opt-in from the top bar toggle and remembered per browser. */
export function useTheme() {
  const [theme, setTheme] = useState(readTheme);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try {
      window.localStorage.setItem(STORAGE_KEY, theme);
    } catch {
      /* ignore */
    }
  }, [theme]);

  const toggleTheme = useCallback(() => setTheme((t) => (t === "dark" ? "light" : "dark")), []);
  return { theme, toggleTheme };
}
