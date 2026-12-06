---
description: Open the Code Village Post dashboard (the paper post office) for this project. Starts the local hub if needed and prints the private link.
disable-model-invocation: true
---

# /village:dashboard

1. If `.code-village/project.json` is missing, say "Run /village:init first." and stop.
2. Call the `dashboard_url` tool of the `village` MCP server.
   - On success, show: "Your post office: <url>" and add one line: the link contains a private token, so do not share it; it works only on this computer.
   - If the tool is missing, say the plugin's MCP server is not connected (check `/mcp` for `plugin:village:post`), and that gates will run in the chat meanwhile.
   - If it returns an error, show it and point to `~/.code-village/hub.log`.
