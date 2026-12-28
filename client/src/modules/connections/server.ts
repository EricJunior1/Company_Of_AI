// Server only. Talks to Composio, which keeps the logins of the company's apps: no app password or token
// ever reaches us. Every call names the tenant as Composio's "user", so an account belongs to the
// company, is connected once, and can never be reached by another company.
// This only connects and disconnects. Agents use the apps through server/policy, never through here.
import { headers } from "next/headers";
import { z } from "zod";
import { auth } from "@/modules/auth/server";
import { APPS, type App, type Connection, connectionsFrom } from "./apps";

const API = "https://backend.composio.dev/api/v3.1";
/** Our login setups at Composio carry this name, so setups made by hand are left alone. */
const SETUP = "Aikya";
const LONGEST_WAIT = 20_000;

const Accounts = z.object({
  items: z.array(
    z.object({
      id: z.string(),
      status: z.string(),
      toolkit: z.object({ slug: z.string() }),
      data: z.object({ displayName: z.unknown().optional() }).nullish(),
    }),
  ),
});
const Setups = z.object({
  items: z.array(z.object({ id: z.string(), name: z.string() })),
});
const NewSetup = z.object({ auth_config: z.object({ id: z.string() }) });
const Link = z.object({ redirect_url: z.url({ protocol: /^https$/ }) });

async function composio(
  method: "GET" | "POST" | "DELETE",
  path: string,
  body?: unknown,
) {
  const res = await fetch(`${API}/${path}`, {
    method,
    headers: {
      "x-api-key": process.env.COMPOSIO_API_KEY ?? "",
      "content-type": "application/json",
    },
    body: body ? JSON.stringify(body) : undefined,
    signal: AbortSignal.timeout(LONGEST_WAIT),
    cache: "no-store",
  });
  if (!res.ok)
    throw new Error(`Composio said ${res.status} to ${method} ${path}`);
  return res.json();
}

async function accountsOf(tenantId: string, slug?: string) {
  const query = new URLSearchParams({ user_ids: tenantId, limit: "100" });
  if (slug) query.set("toolkit_slugs", slug);
  const { items } = Accounts.parse(
    await composio("GET", `connected_accounts?${query}`),
  );
  return items;
}

export async function listConnections(tenantId: string): Promise<Connection[]> {
  return connectionsFrom(await accountsOf(tenantId));
}

/** How people log in to this app. Made once per app, then used by every company. */
async function setupFor({ slug, key }: App) {
  const query = new URLSearchParams({ toolkit_slug: slug, limit: "100" });
  const { items } = Setups.parse(
    await composio("GET", `auth_configs?${query}`),
  );
  const existing = items.find((s) => s.name === SETUP);
  if (existing) return existing.id;

  const login = key
    ? { type: "use_custom_auth", authScheme: key }
    : { type: "use_composio_managed_auth" };
  const made = await composio("POST", "auth_configs", {
    toolkit: { slug },
    auth_config: { ...login, name: SETUP, credentials: {} },
  });
  return NewSetup.parse(made).auth_config.id;
}

/** The page where the user logs in to the app. */
export async function loginPage(tenantId: string, app: App) {
  const link = await composio("POST", "connected_accounts/link", {
    auth_config_id: await setupFor(app),
    user_id: tenantId,
    callback_url: new URL(
      "/api/connections/done",
      process.env.BETTER_AUTH_URL,
    ).toString(),
  });
  return Link.parse(link).redirect_url;
}

/** Removes the company's accounts of this app, and asks the app to end our access. */
export async function disconnect(tenantId: string, { slug }: App) {
  for (const { id } of await accountsOf(tenantId, slug))
    await composio("DELETE", `connected_accounts/${id}?revoke_on_delete=true`);
}

/** Runs one request for the logged-in company. The tenant comes from the session only, never from the request. */
export async function answer(run: (tenantId: string) => Promise<Response>) {
  const session = await auth.api.getSession({ headers: await headers() });
  const tenantId = session?.user.tenantId;
  if (!tenantId) return new Response("not logged in", { status: 401 });
  if (!process.env.COMPOSIO_API_KEY)
    return new Response("COMPOSIO_API_KEY is not set", { status: 503 });
  try {
    return await run(tenantId);
  } catch (error) {
    console.error("connections:", error);
    return new Response("Composio can't be reached", { status: 502 });
  }
}

export const findApp = (slug: string) => APPS.find((a) => a.slug === slug);
