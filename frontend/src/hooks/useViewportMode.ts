import { useEffect, useState } from "react";

export type ViewOverride = "auto" | "pc" | "phone";

const STORAGE_KEY = "finagent_view_mode";

export function useViewportMode() {
  const [isSmallScreen, setIsSmallScreen] = useState<boolean>(() =>
    typeof window !== "undefined" ? window.innerWidth < 768 : false
  );

  const [override, setOverride] = useState<ViewOverride>(() => {
    if (typeof window === "undefined") return "auto";
    const saved = window.localStorage.getItem(STORAGE_KEY);
    return saved === "pc" || saved === "phone" ? saved : "auto";
  });

  useEffect(() => {
    const mq = window.matchMedia("(max-width: 767px)");
    const onChange = (e: MediaQueryListEvent) => setIsSmallScreen(e.matches);
    setIsSmallScreen(mq.matches);
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);

  const updateOverride = (next: ViewOverride) => {
    setOverride(next);
    window.localStorage.setItem(STORAGE_KEY, next);
  };

  const activeMode: "pc" | "phone" =
    override === "auto" ? (isSmallScreen ? "phone" : "pc") : override;

  return { activeMode, override, setOverride: updateOverride, isSmallScreen };
}
