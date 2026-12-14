"use client";

import { createContext, useContext, useState, type ReactNode } from "react";

type TamperState = {
  tampered: boolean;
  setTampered: (value: boolean) => void;
};

const TamperContext = createContext<TamperState>({
  tampered: false,
  setTampered: () => undefined,
});

export function TamperProvider({ children }: { children: ReactNode }) {
  const [tampered, setTampered] = useState(false);
  return (
    <TamperContext.Provider value={{ tampered, setTampered }}>
      {children}
    </TamperContext.Provider>
  );
}

export function useTamperState(): TamperState {
  return useContext(TamperContext);
}
