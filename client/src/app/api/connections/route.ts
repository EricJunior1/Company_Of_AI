// GET: the apps this company has connected.
import { answer, listConnections } from "@/modules/connections/server";

export const GET = () =>
  answer(async (tenantId) => Response.json(await listConnections(tenantId)));
