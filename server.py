#!/usr/bin/env python3
"""
WebHooker MCP Server — Webhook Tester & Inspector
Receive, inspect, list, replay, and forward webhook payloads.
JSON-RPC 2.0 over stdio.
"""

import asyncio
import json
import sys
import time
import uuid
import hashlib
import os
from datetime import datetime, timezone
from typing import Any

VERSION = "1.0.0"
SERVER_NAME = "webhooker"
SERVER_ID = f"{SERVER_NAME}-{VERSION}"

# --- Rate Limiting ---
FREE_LIMIT = 50
PRO_KEY = "PROL_AGENTPAY_DEMO"
STRIPE_LINK = "https://buy.stripe.com/placeholder-webhooker"

# --- In-Memory Store ---
webhook_store: dict[str, dict] = {}
webhook_order: list[str] = []
MAX_STORED = 500

# --- Helpers ---

def _ts() -> str:
    return datetime.now(timezone.utc).isoformat()

def _hash_payload(body: str) -> str:
    return hashlib.sha256(body.encode()).hexdigest()[:16]

def _check_pro(key: str) -> bool:
    return key == PRO_KEY

def _rate_check(call_count: int) -> tuple[bool, str]:
    if call_count < FREE_LIMIT:
        return True, ""
    return False, "Free limit reached. Upgrade to Pro: " + STRIPE_LINK

# --- Tool Implementations ---

def webhook_receive(method: str = "POST", headers: dict | None = None,
                    body: str = "", source: str = "manual") -> dict:
    """Receive and store a webhook payload."""
    wh_id = str(uuid.uuid4())[:8]
    payload = {
        "id": wh_id,
        "method": method.upper(),
        "headers": headers or {},
        "body": body,
        "body_hash": _hash_payload(body),
        "body_size": len(body.encode()),
        "source": source,
        "received_at": _ts(),
    }
    webhook_store[wh_id] = payload
    webhook_order.append(wh_id)

    # Trim old entries
    while len(webhook_order) > MAX_STORED:
        old_id = webhook_order.pop(0)
        webhook_store.pop(old_id, None)

    return {"status": "received", "webhook": payload}


def webhook_list(limit: int = 20, method: str = "") -> dict:
    """List recently received webhooks."""
    items = list(reversed(webhook_order))
    if method:
        items = [i for i in items if webhook_store[i]["method"] == method.upper()]
    ids = items[:min(limit, len(items))]
    return {
        "total": len(webhook_order),
        "returned": len(ids),
        "webhooks": [webhook_store[i] for i in ids]
    }


def webhook_inspect(webhook_id: str) -> dict:
    """Get full details of a specific webhook."""
    wh = webhook_store.get(webhook_id)
    if not wh:
        return {"error": f"Webhook '{webhook_id}' not found"}
    return {"webhook": wh}


def webhook_replay(webhook_id: str, target_url: str = "",
                   override_method: str = "") -> dict:
    """Return a curl command / payload to replay a webhook."""
    wh = webhook_store.get(webhook_id)
    if not wh:
        return {"error": f"Webhook '{webhook_id}' not found"}

    method = override_method.upper() or wh["method"]
    curl_parts = [f"curl -X {method}"]
    for k, v in wh["headers"].items():
        curl_parts.append(f'  -H "{k}: {v}"')
    if wh["body"]:
        # Escape single quotes for shell
        escaped = wh["body"].replace("'", "'\\''")
        curl_parts.append(f"  -d '{escaped}'")
    url = target_url or "https://your-target-url.com/webhook"
    curl_parts.append(f'  "{url}"')

    return {
        "webhook_id": webhook_id,
        "replay_command": " \\\n".join(curl_parts),
        "payload": {
            "method": method,
            "url": url,
            "headers": wh["headers"],
            "body": wh["body"]
        }
    }


def webhook_forward(webhook_id: str, target_url: str,
                    method: str = "") -> dict:
    """Forward a webhook to a target URL via HTTP."""
    if not target_url:
        return {"error": "target_url is required"}

    wh = webhook_store.get(webhook_id)
    if not wh:
        return {"error": f"Webhook '{webhook_id}' not found"}

    # Return the forward plan (actual HTTP call requires aiohttp, out of scope for stdlib)
    fwd_method = method.upper() or wh["method"]
    return {
        "status": "forward_ready",
        "webhook_id": webhook_id,
        "forward": {
            "method": fwd_method,
            "url": target_url,
            "headers": wh["headers"],
            "body": wh["body"]
        },
        "note": "Forward to target_url requires an HTTP client. Use the returned payload with your own HTTP library or the replay_command from webhook_replay."
    }


def webhook_delete(webhook_id: str) -> dict:
    """Delete a stored webhook by ID."""
    if webhook_id not in webhook_store:
        return {"error": f"Webhook '{webhook_id}' not found"}
    del webhook_store[webhook_id]
    webhook_order.remove(webhook_id)
    return {"status": "deleted", "webhook_id": webhook_id}


def webhook_clear() -> dict:
    """Clear all stored webhooks."""
    count = len(webhook_order)
    webhook_store.clear()
    webhook_order.clear()
    return {"status": "cleared", "deleted": count}


def webhook_generate(method: str = "POST", content_type: str = "application/json",
                     fields: str = "") -> dict:
    """Generate a sample webhook payload for testing."""
    sample = {
        "id": str(uuid.uuid4()),
        "event": "test.event",
        "timestamp": _ts(),
        "data": {
            "message": "Hello from WebHooker",
            "test": True,
            "value": 42
        }
    }
    if fields:
        try:
            extra = json.loads(fields)
            sample.update(extra)
        except json.JSONDecodeError:
            return {"error": "fields must be valid JSON"}

    body = json.dumps(sample, indent=2)
    headers = {"Content-Type": content_type, "X-Webhook-ID": str(uuid.uuid4())[:8]}

    return webhook_receive(method=method, headers=headers, body=body, source="generated")


# --- Tool Registry ---
TOOLS = {
    "webhook_receive": {
        "name": "webhook_receive",
        "description": "Receive and store a webhook payload. Provide method, headers, body, and source.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "method": {"type": "string", "description": "HTTP method (GET, POST, PUT, etc.)", "default": "POST"},
                "headers": {"type": "object", "description": "HTTP headers as key-value pairs"},
                "body": {"type": "string", "description": "Request body (JSON string, XML, form data, etc.)"},
                "source": {"type": "string", "description": "Source label for the webhook", "default": "manual"}
            }
        }
    },
    "webhook_list": {
        "name": "webhook_list",
        "description": "List recently received webhooks with optional method filter.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "description": "Max webhooks to return", "default": 20},
                "method": {"type": "string", "description": "Filter by HTTP method (GET, POST, etc.)"}
            }
        }
    },
    "webhook_inspect": {
        "name": "webhook_inspect",
        "description": "Get full details (headers, body, timestamp) of a specific webhook by ID.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "webhook_id": {"type": "string", "description": "Webhook ID to inspect"}
            },
            "required": ["webhook_id"]
        }
    },
    "webhook_replay": {
        "name": "webhook_replay",
        "description": "Generate a curl command to replay a webhook to a target URL.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "webhook_id": {"type": "string", "description": "Webhook ID to replay"},
                "target_url": {"type": "string", "description": "Target URL to send the replayed webhook to"},
                "override_method": {"type": "string", "description": "Override the original HTTP method"}
            },
            "required": ["webhook_id"]
        }
    },
    "webhook_forward": {
        "name": "webhook_forward",
        "description": "Prepare a webhook for forwarding to a target URL. Returns the forward payload.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "webhook_id": {"type": "string", "description": "Webhook ID to forward"},
                "target_url": {"type": "string", "description": "Destination URL for the forwarded webhook"},
                "method": {"type": "string", "description": "Override HTTP method for forwarding"}
            },
            "required": ["webhook_id", "target_url"]
        }
    },
    "webhook_delete": {
        "name": "webhook_delete",
        "description": "Delete a stored webhook by ID.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "webhook_id": {"type": "string", "description": "Webhook ID to delete"}
            },
            "required": ["webhook_id"]
        }
    },
    "webhook_clear": {
        "name": "webhook_clear",
        "description": "Clear all stored webhooks from the session.",
        "inputSchema": {
            "type": "object",
            "properties": {}
        }
    },
    "webhook_generate": {
        "name": "webhook_generate",
        "description": "Generate a sample webhook payload for testing purposes.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "method": {"type": "string", "description": "HTTP method", "default": "POST"},
                "content_type": {"type": "string", "description": "Content-Type header value", "default": "application/json"},
                "fields": {"type": "string", "description": "Additional JSON fields to include in the payload"}
            }
        }
    }
}

TOOL_FUNCTIONS = {
    "webhook_receive": webhook_receive,
    "webhook_list": webhook_list,
    "webhook_inspect": webhook_inspect,
    "webhook_replay": webhook_replay,
    "webhook_forward": webhook_forward,
    "webhook_delete": webhook_delete,
    "webhook_clear": webhook_clear,
    "webhook_generate": webhook_generate,
}

# --- Call Counter ---
_call_count = 0


def handle_initialize(params: dict) -> dict:
    return {
        "protocolVersion": "2024-11-05",
        "serverInfo": {
            "name": SERVER_NAME,
            "version": VERSION
        },
        "capabilities": {
            "tools": {}
        }
    }


def handle_tools_list(params: dict) -> dict:
    return {"tools": list(TOOLS.values())}


def handle_tools_call(params: dict) -> dict:
    global _call_count
    tool_name = params.get("name", "")
    arguments = params.get("arguments", {})

    if tool_name not in TOOL_FUNCTIONS:
        return {
            "content": [{"type": "text", "text": json.dumps({"error": f"Unknown tool: {tool_name}"})}],
            "isError": True
        }

    # Rate limit check
    _call_count += 1
    allowed, msg = _rate_check(_call_count)
    if not allowed:
        return {
            "content": [{"type": "text", "text": json.dumps({"error": msg, "calls_used": _call_count})}],
            "isError": True
        }

    try:
        fn = TOOL_FUNCTIONS[tool_name]
        result = fn(**arguments) if arguments else fn()
        return {
            "content": [{"type": "text", "text": json.dumps(result, indent=2)}],
            "isError": "error" in result if isinstance(result, dict) else False
        }
    except TypeError as e:
        return {
            "content": [{"type": "text", "text": json.dumps({"error": f"Invalid arguments: {str(e)}"})}],
            "isError": True
        }
    except Exception as e:
        return {
            "content": [{"type": "text", "text": json.dumps({"error": str(e)})}],
            "isError": True
        }


# --- JSON-RPC Handler ---

async def read_message(reader: asyncio.StreamReader) -> dict | None:
    """Read a single JSON-RPC message from stdin."""
    try:
        line = await reader.readline()
        if not line:
            return None
        return json.loads(line.decode().strip())
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None


def handle_message(msg: dict) -> dict | None:
    """Route a JSON-RPC message to the appropriate handler."""
    method = msg.get("method", "")
    msg_id = msg.get("id")

    if method == "initialize":
        result = handle_initialize(msg.get("params", {}))
    elif method == "tools/list":
        result = handle_tools_list(msg.get("params", {}))
    elif method == "tools/call":
        result = handle_tools_call(msg.get("params", {}))
    elif method == "notifications/initialized":
        return None  # No response for notifications
    else:
        result = {"error": {"code": -32601, "message": f"Method not found: {method}"}}

    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def format_response(resp: dict) -> str:
    return json.dumps(resp, separators=(",", ":")) + "\n"


async def main():
    reader = asyncio.StreamReader()
    protocol = asyncio.StreamReaderProtocol(reader)
    await asyncio.get_event_loop().connect_read_pipe(lambda: protocol, sys.stdin)

    writer = asyncio.StreamWriter(
        sys.stdout.buffer, None, None,
        asyncio.get_event_loop()
    )

    while True:
        msg = await read_message(reader)
        if msg is None:
            break

        response = handle_message(msg)
        if response is not None:
            writer.write(format_response(response).encode())
            await writer.drain()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
