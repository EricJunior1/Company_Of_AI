// Was somebody called? "Hey ROX", "Hey Manager". Speech to text often writes a name differently ("hey rocks", "hey Rhea"), so
// words are compared by how they sound. Without a hey nobody is called: names come up in normal talk too.
import type { AgentId } from "@/modules/office/agents";

export type Callable = { id: AgentId; name: string; job: string };

const HEY = new Set(
  "hey hay hei heya hi hii hello helo हे हेय हाय हैलो हेलो अरे".split(" "),
);

/** Letters that sound the same become the same: "Rocks" and "ROX" are both "roks". */
export function sound(text: string) {
  return text
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^\p{L}\p{M}\p{N}]/gu, "")
    .replace(/x/g, "ks")
    .replace(/ph/g, "f")
    .replace(/ck|q|c(?![eih])/g, "k")
    .replace(/z|c(?=[ei])/g, "s")
    .replace(/w/g, "v")
    .replace(/(?<=.)h/g, "")
    .replace(/ee|ea|y/g, "i")
    .replace(/(.)\1+/g, "$1");
}

/** How many letters have to change to make one into the other. */
function distance(a: string, b: string) {
  let row = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    const next = [i];
    for (let j = 1; j <= b.length; j++)
      next[j] = Math.min(
        row[j] + 1,
        next[j - 1] + 1,
        row[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1),
      );
    row = next;
  }
  return row[b.length];
}

/** 0: the same. Null: something else. */
function off(heard: string, wanted: string) {
  if (!heard || heard[0] !== wanted[0]) return null;
  const allowed = wanted.length <= 2 ? 0 : wanted.length <= 5 ? 1 : 2;
  const by = distance(heard, wanted);
  return by <= allowed ? by : null;
}

/** Who was called, and what was said after the name. */
export function findCall(heard: string, team: Callable[]) {
  const words = heard.trim().split(/\s+/);
  let best: { id: AgentId; rest: string; by: number; long: number } | null =
    null;
  for (let at = 0; at < words.length - 1; at++) {
    if (!HEY.has(words[at].toLowerCase().replace(/[.,!?]/g, ""))) continue;
    // "product manager" is two words, and GTM can arrive as "G T M"
    for (const { id, name, job } of team)
      for (const wanted of [name, job].map(sound))
        for (let count = 1; count <= 4 && at + count < words.length; count++) {
          const by = off(
            sound(words.slice(at + 1, at + 1 + count).join("")),
            wanted,
          );
          if (by === null) continue;
          if (best && (by > best.by || (by === best.by && count <= best.long)))
            continue;
          const rest = words
            .slice(at + 1 + count)
            .join(" ")
            .replace(/^[\s.,!?]+/, "");
          best = { id, rest, by, long: count };
        }
  }
  return best && { id: best.id, rest: best.rest };
}
