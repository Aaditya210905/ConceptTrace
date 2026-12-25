import { create } from "zustand";
type State = {
  preferences: Record<string, boolean>;
  setAI: (provider: string, on: boolean) => void;
};
export const useLearning = create<State>((set) => ({
  preferences: { ollama: true },
  setAI: (provider, on) =>
    set((s) => ({ preferences: { ...s.preferences, [provider]: on } })),
}));
export function useAI(provider: string) {
  return useLearning((s) => s.preferences[provider] ?? false);
}
