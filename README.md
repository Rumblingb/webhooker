# WebHooker 🔗

**Webhook Tester & Inspector MCP Server** — Receive, inspect, replay, and forward webhook payloads from your MCP client.

[![GitHub Pages](https://img.shields.io/badge/docs-GitHub%20Pages-orange)](https://rumblingb.github.io/webhooker/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![MCP 1.0](https://img.shields.io/badge/MCP-1.0-blue)](https://modelcontextprotocol.io)
[![Smithery](https://img.shields.io/badge/Smithery-ready-green)](https://smithery.ai)

---

## 🛠️ Tools

| Tool | Description |
|------|-------------|
| `webhook_receive` | Receive and store a webhook payload with method, headers, body, and source label |
| `webhook_list` | List recently received webhooks, optionally filtered by HTTP method |
| `webhook_inspect` | Get full details of a specific webhook by ID (headers, body, timestamp) |
| `webhook_replay` | Generate a curl command to replay a webhook to any target URL |
| `webhook_forward` | Prepare a webhook for forwarding with method/header/body override |
| `webhook_delete` | Delete a specific webhook by ID |
| `webhook_clear` | Clear all stored webhooks from the session |
| `webhook_generate` | Generate a sample webhook payload for testing |

---

## 💰 Pricing

| Tier | Calls | Price |
|------|-------|-------|
| **Free** | 50 calls/session | $0 |
| **Pro** | Unlimited | **$9/month** |

**Pro Key**: `PROL_AGENTPAY_DEMO`

---

## 📦 Installation

### Local (Python)

```bash
git clone https://github.com/Rumblingb/webhooker.git
cd webhooker
pip install -r requirements.txt
python server.py
```

### Smithery

```bash
npx @smithery-ai/cli@latest install webhooker
```

### Claude Desktop / Hermes Agent

Add to your MCP config:

```json
{
  "mcpServers": {
    "webhooker": {
      "command": "python",
      "args": ["server.py"],
      "cwd": "/path/to/webhooker"
    }
  }
}
```

---

## 🚀 Usage Examples

### Receive a webhook

```
Tool: webhook_receive
Args: {
  "method": "POST",
  "headers": {"Content-Type": "application/json", "X-Signature": "sha256=abc123"},
  "body": "{\"event\": \"order.created\", \"amount\": 4999}",
  "source": "stripe"
}
```

### List recent webhooks

```
Tool: webhook_list
Args: { "limit": 10, "method": "POST" }
```

### Replay a webhook

```
Tool: webhook_replay
Args: { "webhook_id": "a1b2c3d4", "target_url": "https://your-app.com/webhook" }
```

Returns:
```bash
curl -X POST \
  -H "Content-Type: application/json" \
  -H "X-Signature: sha256=abc123" \
  -d '{"event": "order.created", "amount": 4999}' \
  "https://your-app.com/webhook"
```

---

## 🏗️ Architecture

```
┌─────────────┐     stdio      ┌──────────────┐
│  MCP Client │ ◄────────────► │  WebHooker   │
│ (Claude,    │   JSON-RPC 2.0 │  server.py   │
│  Hermes,    │                │              │
│  Cursor)    │                │ ┌──────────┐ │
└─────────────┘                │ │ In-Memory│ │
                               │ │  Store   │ │
                               │ │ (500 max)│ │
                               │ └──────────┘ │
                               └──────────────┘
```

- **Transport**: stdio (JSON-RPC 2.0)
- **Storage**: In-memory (up to 500 webhooks)
- **Dependencies**: Python 3.10+, `mcp>=1.0.0` only
- **Rate Limiting**: 50 free calls/session

---

## ⚠️ Error Handling

All errors are returned as structured JSON, never thrown as exceptions:

```json
{
  "error": "Webhook 'xyz' not found"
}
```

```json
{
  "error": "Free limit reached. Upgrade to Pro: https://buy.stripe.com/..."
}
```

---

## 📄 License

MIT — see [LICENSE](LICENSE)

---

**Built by [AgentPay Labs](https://github.com/Rumblingb)** — One micro-SaaS MCP server every day.
