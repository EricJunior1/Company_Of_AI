// What each kind of step looks like. One icon means one thing, everywhere in the panel.
// A new tool of ours in shared/tools.json needs a line here (story.test.ts checks). Connected apps show their logo.
import {
  Brain,
  FileText,
  Globe,
  GraduationCap,
  type LucideIcon,
  Newspaper,
  ScrollText,
  Wrench,
} from "lucide-react";
import { APPS, logoOf } from "../connections/apps.ts";
import type { Step } from "./types.ts";

export type StepKind = { name: string } & (
  | { Icon: LucideIcon; logo?: undefined }
  | { logo: string }
);

export const THINKING: StepKind = { name: "Thinking", Icon: Brain };
export const OTHER: StepKind = { name: "Tool", Icon: Wrench };
const TOOLS: Record<string, StepKind> = {
  search_web: { name: "Web search", Icon: Globe },
  search_news: { name: "News search", Icon: Newspaper },
  search_papers: { name: "Research papers", Icon: GraduationCap },
  search_patents: { name: "Patents", Icon: ScrollText },
  read_page: { name: "Reading a page", Icon: FileText },
};

export function kindOf({ kind, tool }: Pick<Step, "kind" | "tool">): StepKind {
  if (kind === "progress") return THINKING;
  const app = APPS.find((a) => tool?.startsWith(`${a.slug}_`));
  if (app) return { name: app.name, logo: logoOf(app) };
  return TOOLS[tool ?? ""] ?? OTHER;
}
