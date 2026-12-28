// The app's login ends here, in its own small window: tell the dialog to look again, then close.
// It says nothing about success, because the dialog asks Composio for that.
import { HOME } from "@/modules/auth/flow";
import { CHANNEL } from "@/modules/connections/apps";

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

export const GET = () =>
  new Response(PAGE, { headers: { "content-type": "text/html" } });
