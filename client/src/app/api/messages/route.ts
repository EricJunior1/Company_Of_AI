// POST { id, agent, text }: say something to an agent, in the open chat with it. The worker makes it answer.
// The browser picks the id, so the same message sent twice is one message.
import { z } from "zod";
import { sendMessage } from "@/modules/activity/server";
import { AGENTS } from "@/modules/office/agents";
import { owner } from "@/modules/vault/server";

const Message = z.object({
  id: z.uuid(),
  agent: z.string(),
  text: z.string().trim().min(1).max(20_000),
});

export async function POST(request: Request) {
  const me = await owner();
  if (!me) return new Response("not logged in", { status: 401 });

  const body = Message.safeParse(await request.json().catch(() => null));
  const agent = AGENTS.find((a) => a.id === body.data?.agent);
  if (!body.success || !agent)
    return new Response("invalid message", { status: 400 });

  await sendMessage(me, agent, body.data);
  return new Response(null, { status: 204 });
}
