// The company's connected apps, shared by the sidebar and the dialog.
// Connecting opens the app's login in a small window, so the office stays open.
import { useEffect } from "react";
import { create } from "zustand";
import { APPS, type App, CHANNEL, type Connection } from "./apps";
import { showConnected } from "./ConnectedToast";

const WINDOW = "popup,width=560,height=760";

type Connections = {
  /** Whether the dialog is open. Any button in the app can open it. */
  open: boolean;
  setOpen: (open: boolean) => void;
  /** undefined until we know */
  connections?: Connection[];
  /** the slug of the app we are working on */
  busy?: string;
  problem: string;
  load: () => Promise<void>;
  connect: (app: App) => Promise<void>;
  disconnect: (app: App) => Promise<void>;
};

export const useConnections = create<Connections>((set, get) => ({
  open: false,
  setOpen: (open) => set({ open }),
  problem: "",

  async load() {
    try {
      const connections: Connection[] = await (await ask("GET")).json();
      set({ connections, problem: "" });
      const on = connections.filter((c) => c.state === "connected");
      const done = started.get().filter((s) => on.some((c) => c.slug === s));
      started.set(started.get().filter((s) => !done.includes(s)));
      for (const app of APPS)
        if (done.includes(app.slug)) showConnected(app, get().open);
    } catch (error) {
      set({ problem: (error as Error).message });
    }
  },

  async connect({ slug }) {
    // Opened during the click itself, or the browser blocks it. The address follows when we have it.
    const login = window.open("", "", WINDOW);
    set({ busy: slug, problem: "" });
    try {
      const { url } = await (await ask("POST", slug)).json();
      started.set([...new Set([...started.get(), slug])]);
      if (login) {
        login.opener = null; // the app's page gets no handle on ours
        login.location.replace(url);
      } else window.location.assign(url);
    } catch (error) {
      login?.close();
      set({ problem: (error as Error).message });
    }
    set({ busy: undefined });
  },

  async disconnect({ slug }) {
    set({ busy: slug, problem: "" });
    try {
      await ask("DELETE", slug);
      set({ connections: get().connections?.filter((c) => c.slug !== slug) });
    } catch (error) {
      set({ problem: (error as Error).message });
    }
    set({ busy: undefined });
  },
}));

/** Loads the apps, then looks again when a login may have finished. Used once, by the sidebar. */
export function useFreshConnections() {
  useEffect(() => {
    const { load } = useConnections.getState();
    // Coming back to the window only matters when there is something to wait for
    const onFocus = () => {
      if (useConnections.getState().open || started.get().length) load();
    };
    load();
    const channel = new BroadcastChannel(CHANNEL);
    channel.onmessage = load;
    window.addEventListener("focus", onFocus);
    return () => {
      channel.close();
      window.removeEventListener("focus", onFocus);
    };
  }, []);
}

/** Apps whose login was started in this tab. Kept in the tab, because the login can replace our page. */
const KEY = "connecting";
const started = {
  get: () => (sessionStorage.getItem(KEY) ?? "").split(",").filter(Boolean),
  set: (slugs: string[]) => sessionStorage.setItem(KEY, slugs.join(",")),
};

const problemOf = (status?: number) =>
  status === 503
    ? "Add COMPOSIO_API_KEY to the .env file and start Aikya again."
    : status === 401
      ? "You are logged out. Reload the page to log in."
      : "Your apps can't be reached right now.";

async function ask(method: string, slug = "") {
  const path = slug ? `/api/connections/${slug}` : "/api/connections";
  const res = await fetch(path, { method }).catch(() => null);
  if (!res?.ok) throw new Error(problemOf(res?.status));
  return res;
}
