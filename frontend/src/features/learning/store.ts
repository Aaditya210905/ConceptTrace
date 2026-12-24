import { create } from "zustand";
type State = { ai: boolean; toggleAI: () => void };
export const useLearning = create<State>((set) => ({
  ai: false,
  toggleAI: () => set((s) => ({ ai: !s.ai })),
}));
