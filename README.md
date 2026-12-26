# Neilz Bridge 1.8.0

The menu is titled **Roblox Studio | Neilz** as cosmetic branding. The MCP server always reports the actual runtime: **Roblox Studio** or **Roblox Player**. A menu title does not grant Studio APIs, source access, or server authority.

This update removes the Studio-only startup guard introduced in 1.7.0, which stopped the menu from appearing in Player. Both files must be updated together; this release uses bridge protocol 5.

## Setup

1. Install Node.js 22 or newer and download `server.mjs` and `neilz bridge.luau`.
2. Beside `server.mjs`, run `npm install @modelcontextprotocol/sdk@1.32.0`.
3. Configure the MCP client with command `node` and the absolute path to `server.mjs` as its argument. The server supports Codex, Claude Code and other stdio MCP clients.
4. In Studio, use a local plugin or the edit-mode Command Bar. Studio uses `HttpService:RequestAsync`; approve localhost access if prompted. Ordinary LocalScripts do not provide plugin HTTP or source privileges.
5. In an authorized Player environment, the menu requires GUI access and an available executor HTTP function (`request`, `http_request`, or `syn.request`). Availability depends on the runtime. No Studio-only assertion runs before menu creation.
6. Choose the MCP application in the menu, match the local bridge port (8080–9000), and connect. Right Shift toggles the menu. Configure the actual AI provider in the MCP application's settings.

Restart MCP clients after replacing `server.mjs`, then rerun the updated Luau client. Existing Codex and Claude Code registrations can keep the same server path.

## Runtime and permissions

`get_roblox_runtime_context` returns the actual `application`, `isStudio`, execution context, Edit/Play mode, place IDs, permissions and exposed capabilities. Runtime responses include `environment`. Listening status alone does not verify a connected runtime. MCP initialization instructions explicitly explain that the menu's Studio title is branding.

Explorer access follows the connected runtime's actual privileges. Source reading is limited to LocalScripts, requires available source APIs, and does not decompile scripts. Player access may therefore return a source-unavailable error.

Code execution requires the Run scripts menu permission and usable `loadstring`. `capabilities.loadstringExposed` only reports whether that global is a function. Execution in a Player executor is client-side; it does not imply Studio or server access. A scheduling response does not confirm completion. Console logs are collected only while enabled.

Screenshots and input require Windows, separate menu permissions, and a hidden menu. Native helpers select `RobloxStudioBeta` or `RobloxPlayerBeta` according to the reported runtime, validate focus, and reject mismatched applications. Gameplay input requires a running Play session and supports only limited gameplay keys and mouse actions. It does not support OS shortcuts.

Source reading, screenshots, code execution and gameplay input remain off by default. The HTTP server stays on `127.0.0.1` and supports up to 20 shared AI clients.
