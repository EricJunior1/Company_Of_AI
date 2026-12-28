// Whether the side panel is open, and whose work it shows. Any button in the app can change it.
import { create } from "zustand";
import type { AgentId } from "@/modules/office/agents";

type Panel = {
  open: boolean;
  agent: AgentId;
  /** an older chat, or null for now */
  session: string | null;
  toggle: () => void;
  close: () => void;
  look: (agent: AgentId, session?: string | null) => void;
};

export const useActivityPanel = create<Panel>((set) => ({
  open: false,
  agent: "rox",
  session: null,
  toggle: () => set((s) => ({ open: !s.open })),
  close: () => set({ open: false }),
  look: (agent, session = null) => set({ agent, session }),
}));
