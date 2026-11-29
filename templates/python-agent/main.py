"""Starter Cager agent: one model call through the Cager model gateway, then exit 0.

In a run the platform mounts three files at /run/secrets/gateway: `api_key` (this run's own key), `endpoint` (the
gateway's base URL, ending in /v1) and `model` (your workspace's model alias). The run has no other environment and no
open internet; the gateway is the way out. Standard library only. The key is never printed.

Local try-out: put the three files in a directory and set GATEWAY_DIR to it.
"""

import json
import os
import sys
import urllib.error
import urllib.request

DIR = os.environ.get("GATEWAY_DIR", "/run/secrets/gateway")
TIMEOUT_SECONDS = 60
PROMPT = "Say hello to Cager in one short sentence."


def read(name):
    with open(os.path.join(DIR, name), encoding="utf-8") as handle:
        return handle.read().strip()


def chat(endpoint, key, model, prompt):
    """One OpenAI-style chat completion; returns the reply text."""
    request = urllib.request.Request(
        endpoint.rstrip("/") + "/chat/completions",
        data=json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}], "max_tokens": 64}).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310 - the gateway's own URL
        body = json.loads(response.read())
    return body["choices"][0]["message"]["content"]


def main():
    try:
        key, endpoint, model = read("api_key"), read("endpoint"), read("model")
    except OSError:
        print("my-agent result=no-gateway-files")
        return 2
    try:
        reply = chat(endpoint, key, model, PROMPT)
    except urllib.error.HTTPError as error:
        print("my-agent result=gateway-error status=%d" % error.code)
        return 1
    except (OSError, ValueError, KeyError, IndexError):
        print("my-agent result=unreachable")
        return 1
    print("my-agent reply: %s" % reply.strip()[:200])
    print("my-agent result=ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
