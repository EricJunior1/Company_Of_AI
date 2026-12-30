// The chat answer you are waiting for, live. No connection while the tab is hidden: a browser only allows a
// few at once.
import { useEffect, useState } from "react";
import { Live } from "./types";

const AGAIN_MS = 5000;

export function useLive() {
  const [live, setLive] = useState<Live>(null);

  useEffect(() => {
    let events: EventSource | undefined;
    let retry: ReturnType<typeof setTimeout> | undefined;
    const stop = () => {
      clearTimeout(retry);
      events?.close();
    };
    const start = () => {
      stop();
      if (document.hidden) return;
      events = new EventSource("/api/activity/live");
      events.addEventListener("live", (e) =>
        setLive(Live.parse(JSON.parse(e.data))),
      );
      events.onerror = () => {
        // after an error page the browser gives up, so we ask again ourselves
        if (events?.readyState === EventSource.CLOSED)
          retry = setTimeout(start, AGAIN_MS);
      };
    };
    start();
    document.addEventListener("visibilitychange", start);
    return () => {
      document.removeEventListener("visibilitychange", start);
      stop();
    };
  }, []);

  return live;
}
