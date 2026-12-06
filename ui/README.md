# Dashboard (M2)

`mockup/index.html` is the approved design: a cut-paper post office where each step is a letter that travels between the counters and stops at your desk for a rubber stamp. Open it in a browser to try it; all data in it is sample data.

In M2 a small local server (Python, standard library) will:
- serve this page and feed it live data from `.code-village/state.json` of every registered project;
- expose an MCP tool (`wait_for_human`) that the Postmaster calls at each gate, so you can stamp APPROVED / RETURN TO SENDER / REVERT, ask the explainer, and press Merge from the page instead of the chat.
