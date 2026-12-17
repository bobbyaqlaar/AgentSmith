"use client";

import { useSyncExternalStore } from "react";

function subscribeDarkClass(onStoreChange: () => void): () => void {
  const observer = new MutationObserver(onStoreChange);
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
  return () => observer.disconnect();
}

function getClientDark(): boolean {
  return document.documentElement.classList.contains("dark");
}

export function useIsDark(serverSnapshot: false): boolean;
export function useIsDark(serverSnapshot: null): boolean | null;
export function useIsDark(serverSnapshot: boolean | null): boolean | null {
  return useSyncExternalStore(subscribeDarkClass, getClientDark, () => serverSnapshot);
}
