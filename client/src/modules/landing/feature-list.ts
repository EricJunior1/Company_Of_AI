// The words of the "What can it do for you?" section. The picture for each one is in FeatureScenes.tsx.
import { Ask, Learn, Meet, Personalise, Work } from "./FeatureScenes";

export const FEATURES = [
  {
    id: "agents",
    title: "An agent for every job",
    text: "Each one works on its own, with its own memory, tools and personality. Anything that leaves your company waits for your approval.",
    Scene: Work,
  },
  {
    id: "ask",
    title: "Ask once, get it finished",
    text: "Give a job to the agent who knows it best. Finance writes the weekly revenue report, Product traces the production error, Research reads the papers, and Customer Success finds what people keep asking for.",
    Scene: Ask,
  },
  {
    id: "custom",
    title: "Your choice of mind, voice and name",
    text: "Run any agent on Claude, Gemini, OpenAI, Grok or Qwen. Pick how it sounds and what you call it. Whatever you choose, it keeps going until the goal is done.",
    Scene: Personalise,
  },
  {
    id: "meet",
    title: "Call a meeting, they all show up",
    text: "Start a meeting and ask the whole team at once. Everyone answers for their own work, just like you and your employees on a video call.",
    Scene: Meet,
  },
  {
    id: "learn",
    title: "Better at your company every week",
    text: "Agents remember what worked and what you corrected. Plug in new skills or connect the tools you already use, and they learn those too.",
    Scene: Learn,
  },
];
