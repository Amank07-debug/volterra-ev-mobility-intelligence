"use client";

import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";

interface AskCtx {
  open: boolean;
  seed: { question: string; nonce: number } | null;
  openAsk: (question?: string) => void;
  closeAsk: () => void;
}
const Ctx = createContext<AskCtx>({ open: false, seed: null, openAsk: () => {}, closeAsk: () => {} });

export function AskProvider({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const [seed, setSeed] = useState<AskCtx["seed"]>(null);
  const openAsk = useCallback((question?: string) => {
    if (question) setSeed({ question, nonce: Date.now() });
    setOpen(true);
  }, []);
  const closeAsk = useCallback(() => setOpen(false), []);
  const value = useMemo(() => ({ open, seed, openAsk, closeAsk }), [open, seed, openAsk, closeAsk]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export const useAsk = () => useContext(Ctx);
