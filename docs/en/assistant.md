<!-- words: claude chatgpt gemini mcp ai chat phone tailscale funnel connector -->
[Documentation](index.md) › Plugins and AI

# Print by talking to an AI

Say what you need, the AI prepares the plate, and starts the print when you say yes. Off by default.

> **Partly tested.** Tried with Claude for desktop on Windows, from the request to the G-code. The start of a print: only on simulated printers. ChatGPT and Gemini: not tried.

Settings → **Print by talking to an AI** → turn it on, choose what the AI may do, then **Connect an AI…**. The window gives each command with your own paths. This page explains what happens.

## 1. On the same computer (simplest)

The AI application starts `CeleauSlicer mcp`, a small bridge that talks to the open window. Nothing goes over the network. If CeleauSlicer is closed, the first request opens it.

| Application | How |
| --- | --- |
| Claude for desktop | **Make the extension…** writes a `.mcpb` file. Open it with Claude (Settings → Extensions → Advanced settings → Install extension). |
| Claude Code | `claude mcp add --scope user celeauslicer -- PATH/CeleauSlicer mcp` |
| ChatGPT for desktop, Codex | Settings → MCP servers → Add server → STDIO, command `PATH/CeleauSlicer`, argument `mcp`. Or `codex mcp add celeauslicer -- PATH/CeleauSlicer mcp` |
| Antigravity | `~/.gemini/config/mcp_config.json`: `{"mcpServers": {"celeauslicer": {"command": "PATH/CeleauSlicer", "args": ["mcp"]}}}` |
| Gemini CLI | `gemini mcp add -s user celeauslicer PATH/CeleauSlicer mcp` |

Then: “I want to print a hook for my bike.”

## 2. From the web or a phone, with Tailscale

Claude, ChatGPT and Gemini on the web run on servers far from your home. They cannot see your computer, not even through your Tailscale network, because they are not part of it. Tailscale has two commands, and the difference matters:

| | `tailscale serve` | `tailscale funnel` |
| --- | --- | --- |
| Who can come in | your own devices, in your Tailscale network | anybody on the Internet, by https |
| Good for | ChatGPT for desktop or Claude Code on *another* computer of yours | Claude, ChatGPT and Gemini on the web and on a phone |
| What protects you | your Tailscale network, and the authorization of CeleauSlicer | the authorization of CeleauSlicer alone |

**Steps**

1. Install [Tailscale](https://tailscale.com/download) on the computer of CeleauSlicer and sign in.
2. In a terminal: `tailscale funnel --bg 17615`. The first time, it gives a link where you allow Funnel and https certificates. It then shows an address such as `https://my-computer.my-network.ts.net`.
3. In CeleauSlicer, **Connect an AI… → On the web or a phone**, paste this address and save.
4. In your AI, on the web, add the connector with the address that CeleauSlicer shows (it ends with `/mcp`):
   - Claude: Settings → Connectors → Add custom connector;
   - ChatGPT: Plugins → add a custom MCP server;
   - Gemini: Settings → Connected apps → Add a custom app.
5. A page of your computer opens. In CeleauSlicer, press **Show a code** and type it on that page. Check the name shown: `claude.ai`, `chatgpt.com`…
6. In the application of the AI on your phone, the connector is now there.

**Good to know**

- The computer must be on, awake, and CeleauSlicer open. `--bg` keeps the tunnel after a restart.
- To close the door: `tailscale funnel reset`. It closes everything that Funnel publishes on this computer. To take one AI off, use **Remove** in the settings.
- Funnel makes the name of your computer public: https certificates are written in public registers. Rename the computer in Tailscale first if its name says too much.
- Funnel only opens the ports 443, 8443 and 10000. Keep 443: an AI service may refuse the others. If 443 is already used by something else on this computer, publish CeleauSlicer from another device, or use the ChatGPT tunnel below.
- For your own devices only: `tailscale serve --bg 17615`, the same address, and the same authorization. No public access.
- With ChatGPT, OpenAI also has its own tunnel for private servers, [Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels). It starts the same command, `CeleauSlicer mcp`.

**What each service allows (December 2026, it changes often)**

- **Claude:** custom connectors on the web, then on the phone.
- **ChatGPT:** needs a paid plan, and on some plans it can only read, so it cannot prepare or start a print. The pages of OpenAI do not agree with each other: try it. ChatGPT for desktop has no such limit for a local server.
- **Gemini:** officially adults with a personal account in the United States; elsewhere it depends on the account.

## 3. Without any connection

**Context file…** writes [a file](../CeleauSlicer-context.md) that explains CeleauSlicer to an AI, with your printer and your filaments (no address, no key). Join it to a conversation with any AI, or use **Copy the context**. The AI asks its questions, then writes an *order*:

```json
{"celeau_order": 1, "parts": [{"model": "hook.stl", "use": "strong", "copies": 2}], "filament": "Generic PETG"}
```

Copy it, open the Prepare page, press `Ctrl+V`. The parts are placed and sliced, you look at the result and you start the print yourself.

## What the AI may do with the printer

| Choice | Start of a print |
| --- | --- |
| Prepare only | The file waits on the Printer page. |
| Start if I agree here (default) | You say yes in the chat, then in a window on the computer. |
| Start from the chat | Your yes in the chat is enough. The first print of each printer still asks on the computer. |

Whatever the choice: the AI has to say that you confirmed the empty bed and the filament, a plate changed since then is not started, and nothing starts over a running print. A yes given from a sofa is only as good as your memory of the bed: a part left on it can break the machine. Do not leave a print alone.

**Not tested on a real printer yet.** The extension of Claude for desktop was tried on Windows up to the sliced plate and its G-code; starting and following a print, only on simulated printers. Make the first prints beside the machine.
