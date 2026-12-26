# Neilz Bridge — Roblox Studio MCP

Version 1.7.0 connects an MCP application to **Roblox Studio**. Both files must be updated together; this version uses bridge protocol 4.

## Connect

1. Install Node.js 22 or newer. Download `server.mjs` and `neilz bridge.luau` to a folder.
2. In that folder, run `npm install @modelcontextprotocol/sdk@1.32.0`.
3. Configure your AI application's MCP server with command `node` and the absolute path to `server.mjs` as its argument. For Codex: `codex mcp add neilz-bridge -- node "/absolute/path/to/server.mjs"`.
4. Run `neilz bridge.luau` as a **local Roblox Studio plugin** (recommended), or in Studio's **edit-mode Command Bar**. A normal LocalScript under StarterPlayerScripts cannot provide plugin HTTP and source-reading privileges. Roblox Player is rejected.
5. Approve Studio's localhost HTTP permission if prompted. Select the MCP application in the bridge menu, match its local port (8080–9000), and connect. Configure the actual AI provider in that application's MCP settings.
6. Enable only the permissions you want to use. Right Shift shows or hides the bridge menu. Screenshots, code execution, script-source reading and gameplay input are off by default.

Studio plugin HTTP access is documented in [Roblox's HTTP guide](https://create.roblox.com/docs/cloud-services/http-service).

## What the AI sees

- MCP initialization instructions explicitly identify Roblox Studio and explain execution limits.
- Every tool description names Roblox Studio.
- `get_roblox_studio_context` checks the running client and returns `application`, `isStudio`, Edit/Play mode, client/server flags, place IDs, permissions and runtime capabilities.
- Runtime tool responses include an `environment` object. Script-reading responses now contain both `source` and `environment` in JSON.
- `get_roblox_bridge_status` reports the local MCP service. A listening port or recent poll alone is **not** verification of a Studio session; use the context tool.

## Limits

Explorer and source access are limited by Studio's actual API permissions. Source reading remains restricted to LocalScripts by the bridge menu. Console logs are collected only while enabled.

`run_roblox_script` requires both the menu permission and a usable `loadstring`. The context tool reports `capabilities.loadstringExposed` (whether the global is a function), which does not guarantee that Studio permits compilation in that context. Unsupported or denied calls return an error. This bridge does not enable engine capabilities automatically. A successful scheduling response does not confirm that code finished, and disabling permission cannot stop code that has already started.

Screenshots and mouse/keyboard input require Windows. They target **RobloxStudioBeta**, not Roblox Player. Gameplay input also requires Studio Play mode, its separate menu permission and a hidden bridge menu. It refuses multiple Studio windows, lost focus, covered click targets and OS shortcut keys. The screenshot covers the Studio window's client area, which can include editor panels.

Up to 20 AI clients can share one bridge. The HTTP listener remains bound to `127.0.0.1`. Update both files and restart the MCP application/server before reconnecting.
