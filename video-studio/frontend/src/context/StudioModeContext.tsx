import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

export type StudioMode = "2d" | "3d";

interface StudioModeContextValue {
  mode: StudioMode;
  setMode: (mode: StudioMode) => void;
  toggleMode: () => void;
  is3D: boolean;
}

const STORAGE_KEY = "studio_render_mode";

const StudioModeContext = createContext<StudioModeContextValue>({
  mode: "2d",
  setMode: () => {},
  toggleMode: () => {},
  is3D: false,
});

export function StudioModeProvider({ children }: { children: ReactNode }) {
  const [mode, setModeState] = useState<StudioMode>(() => {
    try {
      const saved = window.localStorage.getItem(STORAGE_KEY);
      return saved === "3d" ? "3d" : "2d";
    } catch {
      return "2d";
    }
  });

  useEffect(() => {
    try {
      window.localStorage.setItem(STORAGE_KEY, mode);
    } catch {
      // ignore storage errors
    }
    document.documentElement.setAttribute("data-engine", mode);
  }, [mode]);

  const setMode = (next: StudioMode) => setModeState(next);
  const toggleMode = () => setModeState((prev) => (prev === "2d" ? "3d" : "2d"));

  return (
    <StudioModeContext.Provider value={{ mode, setMode, toggleMode, is3D: mode === "3d" }}>
      {children}
    </StudioModeContext.Provider>
  );
}

export function useStudioMode() {
  return useContext(StudioModeContext);
}
