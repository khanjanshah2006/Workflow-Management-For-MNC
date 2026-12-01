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

/* The landing page and sign-in screens are designed light only. */
const PUBLIC_PATHS = /^\/($|login)/;

/** Applies the saved theme to <html data-theme> before first paint, except on public pages. */
export function applySavedTheme() {
  if (typeof document === "undefined") return;
  document.documentElement.dataset.theme = PUBLIC_PATHS.test(window.location.pathname) ? "light" : readTheme();
}

/** Public pages (landing, sign-in) are designed light only; call this from their top component. */
export function useLightTheme() {
  useEffect(() => {
    document.documentElement.dataset.theme = "light";
  }, []);
}

/**
 * Light is the default; dark is opt-in from the top bar toggle and remembered per browser.
 * Used by the signed-in shell only: leaving the shell (sign out) puts the page back to light.
 */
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

  useEffect(() => () => {
    document.documentElement.dataset.theme = "light";
  }, []);

  const toggleTheme = useCallback(() => setTheme((t) => (t === "dark" ? "light" : "dark")), []);
  return { theme, toggleTheme };
}
