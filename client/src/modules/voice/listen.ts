// Waits for "Hey <name>" with the browser's own speech to text. Nothing is sent to our server, and it costs nothing.
import { type Recognition, speechMaker } from "@/modules/activity/useSpeech";
import type { AgentId } from "@/modules/office/agents";
import { type Callable, findCall } from "./names";

const AGAIN_MS = 300;
const LONGEST_WAIT_MS = 30_000;
const DONE_MS = 800; // no new words for this long: the sentence is over
const LONGEST_REST_MS = 8000;

/** `rest` gives what is said right after the name, once the person stops talking. Call it when the call can take it. */
export type Called = (id: AgentId, rest: () => Promise<string>) => void;

/** Listens until somebody is called or `stop`. A browser ends listening by itself now and then, so it starts again. */
export function listenForNames(
  team: () => Callable[],
  onCalled: Called,
  onRefused: (error: string) => void,
) {
  const Maker = speechMaker();
  let mic: Recognition | null = null;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let wait = AGAIN_MS;
  let over = false;
  let called: { at: number; rest: string; last: number } | null = null;

  const end = () => {
    over = true;
    clearTimeout(timer);
    if (mic) {
      mic.onresult = mic.onerror = mic.onend = null;
      mic.abort();
    }
    mic = null;
  };

  const rest = async () => {
    const began = performance.now();
    while (called && mic && performance.now() - began < LONGEST_REST_MS) {
      if (performance.now() - called.last > DONE_MS) break;
      await new Promise((go) => setTimeout(go, 50));
    }
    end();
    return called?.rest ?? "";
  };

  const start = () => {
    if (!Maker || over) return;
    const now = new Maker();
    mic = now;
    now.lang = "en-IN"; // names, also between Hindi words
    now.continuous = true;
    now.interimResults = true;
    now.maxAlternatives = 3;
    now.onresult = ({ results, resultIndex }) => {
      wait = AGAIN_MS;
      if (!called) {
        for (let at = resultIndex; at < results.length; at++)
          for (const { transcript } of Array.from(results[at])) {
            const found = findCall(transcript, team());
            if (!found) continue;
            called = { at, rest: found.rest, last: performance.now() };
            onCalled(found.id, rest);
            return;
          }
        return;
      }
      const same = Array.from(results[called.at] ?? [])
        .map((r) => findCall(r.transcript, team()))
        .find((found) => found !== null);
      const after = Array.from(results)
        .slice(called.at + 1)
        .map((r) => r[0].transcript.trim());
      const words = [same?.rest ?? called.rest, ...after]
        .filter(Boolean)
        .join(" ");
      if (words !== called.rest)
        called = { ...called, rest: words, last: performance.now() };
    };
    now.onerror = ({ error }) => {
      if (error === "not-allowed" || error === "service-not-allowed") {
        end();
        onRefused(error);
      } else if (error === "network" || error === "audio-capture")
        wait = Math.min(wait * 2, LONGEST_WAIT_MS);
    };
    now.onend = () => {
      mic = null;
      if (!over && !called) timer = setTimeout(start, wait);
    };
    try {
      now.start();
    } catch {
      timer = setTimeout(start, wait);
    }
  };

  start();
  return end;
}
