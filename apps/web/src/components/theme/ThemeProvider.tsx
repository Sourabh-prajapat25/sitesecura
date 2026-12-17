"use client";

import React, { createContext, useContext, useEffect, useState, useMemo, useCallback } from "react";
import { usePathname } from "next/navigation";

export type Theme = "light" | "dark";

export interface ThemeContextType {
  theme: Theme;
  setTheme: (theme: Theme) => void;
  toggleTheme: () => void;
  mounted: boolean;
}

const ThemeContext = createContext<ThemeContextType | undefined>(undefined);

export const DASHBOARD_THEME_STORAGE_KEY = "sitesecura-dashboard-theme";
export const THEME_STORAGE_KEY = DASHBOARD_THEME_STORAGE_KEY;

function isDashboardRoute(pathname: string | null): boolean {
  if (!pathname) return false;
  return pathname === "/dashboard" || pathname.startsWith("/dashboard/");
}

function applyDocumentDashboardTheme(isDashboard: boolean, activeTheme: Theme) {
  const root = document.documentElement;
  if (!isDashboard) {
    root.classList.remove("dark", "dashboard-theme", "dashboard-theme-dark", "dashboard-theme-light");
    return;
  }

  root.classList.add("dashboard-theme");
  root.classList.toggle("dark", activeTheme === "dark");
  root.classList.toggle("dashboard-theme-dark", activeTheme === "dark");
  root.classList.toggle("dashboard-theme-light", activeTheme === "light");
}

interface ThemeProviderProps {
  children: React.ReactNode;
  defaultTheme?: Theme;
}

export function ThemeProvider({
  children,
  defaultTheme = "dark",
}: ThemeProviderProps) {
  const pathname = usePathname();
  const [theme, setThemeState] = useState<Theme>(defaultTheme);
  const [mounted, setMounted] = useState(false);

  // Read saved dashboard preference safely after mount without touching public site keys
  useEffect(() => {
    let resolvedTheme: Theme = defaultTheme;
    try {
      const stored = localStorage.getItem(DASHBOARD_THEME_STORAGE_KEY);
      if (stored === "dark" || stored === "light") {
        resolvedTheme = stored;
      }
    } catch {
      // Storage unavailable / private mode fallback keeps default dark theme
    }
    setThemeState(resolvedTheme);
    applyDocumentDashboardTheme(isDashboardRoute(pathname), resolvedTheme);
    setMounted(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Synchronize document classes strictly on /dashboard* routes after initial mount;
  // avoids overwriting pre-paint light preference with initial defaultTheme before mount.
  useEffect(() => {
    if (!mounted) return;
    applyDocumentDashboardTheme(isDashboardRoute(pathname), theme);
  }, [mounted, pathname, theme]);

  const setTheme = useCallback(
    (newTheme: Theme) => {
      if (newTheme !== "light" && newTheme !== "dark") return;
      setThemeState(newTheme);

      try {
        localStorage.setItem(DASHBOARD_THEME_STORAGE_KEY, newTheme);
      } catch {
        // Ignore storage errors in restricted contexts
      }

      applyDocumentDashboardTheme(isDashboardRoute(pathname), newTheme);
    },
    [pathname]
  );

  const toggleTheme = useCallback(() => {
    setTheme(theme === "dark" ? "light" : "dark");
  }, [theme, setTheme]);

  const contextValue = useMemo<ThemeContextType>(
    () => ({
      theme,
      setTheme,
      toggleTheme,
      mounted,
    }),
    [theme, setTheme, toggleTheme, mounted]
  );

  return (
    <ThemeContext.Provider value={contextValue}>
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme(): ThemeContextType {
  const context = useContext(ThemeContext);
  if (!context) {
    throw new Error("useTheme must be used within a ThemeProvider");
  }
  return context;
}