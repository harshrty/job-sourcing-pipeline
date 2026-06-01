import { create } from 'zustand';

interface PipelineStore {
  isRunning: boolean;
  activeLogs: string[];
  setRunning: (v: boolean) => void;
  addLog: (log: string) => void;
  clearLogs: () => void;
}

export const usePipelineStore = create<PipelineStore>((set) => ({
  isRunning: false,
  activeLogs: [],
  setRunning: (v) => set({ isRunning: v }),
  addLog: (log) => set((s) => ({ activeLogs: [...s.activeLogs, log] })),
  clearLogs: () => set({ activeLogs: [] }),
}));
