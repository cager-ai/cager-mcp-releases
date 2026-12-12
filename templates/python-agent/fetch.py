import base64
import hashlib
import http.client
import json
import os
import urllib.error
import urllib.parse
import urllib.request

DIR = os.environ.get("GATEWAY_DIR", "/run/secrets/gateway")
TIMEOUT_SECONDS = 15  # above the gateway's 10 s deadline per fetch
MAX_URL = 1024
MAX_BODY = 4096


class FetchError(Exception):
    """A fetch failed; the message is a status or reason, never the key."""


class FetchForbidden(FetchError):
    """403: the host is not declared in cager.json, or the URL is refused."""


class FetchBadRequest(FetchError):
    """400, or the URL failed the local check before any request."""


class FetchRefused(FetchError):
    """502: the gateway tried and refused the page; `reason` is its code."""

    def __init__(self, reason):
        super().__init__("fetch-refused: %s" % reason)
        self.reason = reason


class FetchFailed(FetchError):
    """Any other status, a transport error or a malformed answer; the outcome is unknown."""


def read(name):
    with open(os.path.join(DIR, name), encoding="utf-8") as handle:
        return handle.read().strip()


def _opener():
    # No redirect handler: a redirect never carries the Bearer header anywhere.
    opener = urllib.request.OpenerDirector()
    for handler in (urllib.request.HTTPHandler(), urllib.request.HTTPSHandler(),
                    urllib.request.HTTPDefaultErrorHandler(), urllib.request.HTTPErrorProcessor()):
        opener.add_handler(handler)
    return opener


def _body(url):
    if not isinstance(url, str) or not url.isascii() or len(url) > MAX_URL:
        raise FetchBadRequest("the URL is ASCII and at most %d characters" % MAX_URL)
    try:
        parts = urllib.parse.urlsplit(url)
        port = parts.port
    except ValueError:
        raise FetchBadRequest("the URL does not parse") from None
    if parts.scheme != "https" or not parts.hostname or port not in (None, 443):
        raise FetchBadRequest("only https URLs on port 443")
    body = json.dumps({"url": url}).encode()
    if len(body) > MAX_BODY:
        raise FetchBadRequest("the request body is at most %d bytes" % MAX_BODY)
    return body


def _error_reason(error):
    try:
        return str(json.loads(error.read()).get("reason") or "unknown")[:64]
    except (OSError, ValueError, AttributeError, http.client.HTTPException):
        return "unknown"


def fetch(url):
    """Fetch one https page through the gateway; returns (content_type, bytes). Never retries."""
    body = _body(url)
    try:
        key, endpoint = read("api_key"), read("endpoint")
    except OSError:
        raise FetchFailed("no gateway files") from None
    request = urllib.request.Request(
        endpoint.rstrip("/") + "/fetch",
        data=body,
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with _opener().open(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310 - the gateway's own URL
            answer = json.loads(response.read())
    except urllib.error.HTTPError as error:
        status = error.code
        if status == 403:
            raise FetchForbidden("forbidden") from None
        if status == 400:
            raise FetchBadRequest("bad-request") from None
        if status == 502:
            raise FetchRefused(_error_reason(error)) from None
        raise FetchFailed("status %d" % status) from None
    except (OSError, ValueError, http.client.HTTPException):
        raise FetchFailed("the gateway could not be reached") from None
    try:
        content = base64.b64decode(answer["bodyBase64"], validate=True)
        content_type = str(answer["contentType"])
        digest = str(answer["sha256"]).removeprefix("sha256:")
        size = int(answer["bytes"])
    except (TypeError, KeyError, ValueError):
        raise FetchFailed("a malformed answer") from None
    if size != len(content) or digest != hashlib.sha256(content).hexdigest():
        raise FetchFailed("the body does not match its bytes and sha256")
    return content_type, content
