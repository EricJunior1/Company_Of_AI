// The app's login ends here, in its own small window: tell the dialog to look again, then close.
// It says nothing about success, because the dialog asks Composio for that.
import { HOME } from "@/modules/auth/flow";
import { owner } from "@/modules/auth/session";
import { CHANNEL } from "@/modules/connections/apps";
import { findApp, noteConnected } from "@/modules/connections/server";

const PAGE = `<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width">
<title>Aikya</title>
<body style="display:grid;place-items:center;min-height:90vh;font:16px system-ui;color:#171717">
<p>All done. Taking you back to your office…</p>
<script>
  new BroadcastChannel(${JSON.stringify(CHANNEL)}).postMessage("done");
  setTimeout(() => window.close(), 300);
  // Still here: the browser blocked the small window, so this is the office's own tab
  setTimeout(() => location.replace(${JSON.stringify(HOME)}), 900);
</script>
</body>
</html>`;

export async function GET(
  _: Request,
  { params }: RouteContext<"/api/connections/[app]/done">,
) {
  const app = findApp((await params).app);
  const me = await owner();
  if (app && me)
    // The login itself is done, so trouble here must not keep the window open
    await noteConnected(me, app).catch((error) =>
      console.error("connections:", error),
    );
  return new Response(PAGE, { headers: { "content-type": "text/html" } });
}
