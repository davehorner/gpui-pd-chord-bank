# Control the shell editor through MCP

The desktop JavaScript shell starts gpui-pd's localhost MCP server for its
actual mounted editor, with workspace ID `patch-app`. It does not start another
hidden Pd engine. This is enabled in pd-app.json:

```json
"mcp": { "enabled": true, "port": 0 }
```

`true` is shorthand for enabled with a random port. `false` disables startup.
A port of 0 avoids conflicts between app instances. A fixed port can be set if
an MCP client needs a stable URL. Build/run the shell with:

```text
just dev
# In another terminal:
just mcp-info
```

The runner builds gpui-pd-shell with its optional mcp feature when enabled.
An externally supplied PD_SHELL must include that feature and the current
startMcp JavaScript binding. Startup records its localhost URL and PID in
`.mcp-runtime.json` (ignored by Git). The runner removes its own discovery file
when the process exits. App initialization calls `startMcp(port)` from gpui-pd;
hot reload reuses the endpoint. Packaged native apps can also start it, but
only the launcher sets the discovery-file path by default; otherwise the URL
is returned to JavaScript and logged.

Configure your MCP client's Streamable HTTP connection with the reported URL:

```json
{
  "mcpServers": {
    "pd-patch-app": { "url": "http://127.0.0.1:ACTUAL_PORT/mcp" }
  }
}
```

Client config formats vary; use the URL field supported by your client. Call
`list_workspaces` first, then use `pd_command` with `workspace: "patch-app"`.
Examples:

```json
{"workspace":"patch-app","action":"controls"}
```

```json
{"workspace":"patch-app","action":"volume","argument":"0.5"}
```

```json
{"workspace":"patch-app","action":"mute","argument":"true"}
```

Other actions inspect source, snapshot, current canvas, console, meters and
levels; send Pd messages; start/stop DSP; and add/connect/delete/undo objects.
Changes are live and are not automatically saved to your source patch files.

The endpoint is loopback-only and grants local clients editor control, without
authentication. No shell/process-execution MCP tool is exposed. Set mcp to false
when you do not want a local control endpoint. A closed app has no active server;
MCP cannot enable itself before the application is running.

This config switch starts the native desktop shell endpoint. The WASM/Android
WebView editor still needs gpui-pd's separate token-authorized outbound relay
connection; this setting does not open a server in a browser or the APK.
No client configuration, remote relay, or published Pages site is changed here.
