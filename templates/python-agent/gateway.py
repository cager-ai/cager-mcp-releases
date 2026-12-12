import base64
import hashlib
import http.client
import json
import os
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat, load_pem_private_key

DIR = os.environ.get("GATEWAY_DIR", "/run/secrets/gateway")
FIELD = "credential_gateway"
AGENT_FIELD = "agent_gateway"
TIMEOUT_SECONDS = 60
TOKEN_SECONDS = 90
REFRESH_BEFORE_SECONDS = 15
MAX_ANSWER_BYTES = 4 * 1024 * 1024


class GatewayOff(Exception):
    """This run has no credential gateway (not composed where it runs)."""


class GatewayRefused(Exception):
    """The gateway refused (or withheld) the call; the message is its reason, never a
    value.
    """


class GatewayUnknown(Exception):
    """The call's outcome is unknown: it may have reached the provider."""


class GatewayTransportError(GatewayUnknown):
    pass


def _b64url(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _jws(header, claims, key):
    signing_input = _b64url(json.dumps(header, separators=(",", ":")).encode()) + "." + _b64url(
        json.dumps(claims, separators=(",", ":")).encode()
    )
    return signing_input + "." + _b64url(key.sign(signing_input.encode("ascii")))


def _opener(tls):
    opener = urllib.request.OpenerDirector()
    for handler in (urllib.request.HTTPSHandler(context=tls), urllib.request.HTTPDefaultErrorHandler(),
                    urllib.request.HTTPErrorProcessor()):
        opener.add_handler(handler)
    return opener


def _read_field(directory, field, missing, off):
    try:
        with open(os.path.join(directory, field), encoding="utf-8") as handle:
            raw = handle.read().strip()
    except OSError:
        raise GatewayOff(missing) from None
    if raw == "off":
        raise GatewayOff(off)
    return json.loads(raw)


def _run_key(pem):
    """The run's Ed25519 key and its public JWK."""
    key = load_pem_private_key(pem.encode("ascii"), password=None)
    if not isinstance(key, Ed25519PrivateKey):
        raise ValueError("the run key is Ed25519")
    public = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    return key, {"kty": "OKP", "crv": "Ed25519", "x": _b64url(public)}


def _tls(ca_pem):
    """Trust the gateway's own CA alone, as a partial chain."""
    tls = ssl.create_default_context(cadata=ca_pem)
    tls.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN
    return tls


def _dpop(key, jwk, url, iat, token=None):
    claims = {"htm": "POST", "htu": url, "iat": iat, "jti": uuid.uuid4().hex}
    if token is not None:
        claims["ath"] = _b64url(hashlib.sha256(token.encode("ascii")).digest())
    return _jws({"typ": "dpop+jwt", "alg": "EdDSA", "jwk": jwk}, claims, key)


def _post_json(opener, url, body, headers):
    request = urllib.request.Request(
        url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", **headers}, method="POST"
    )
    try:
        with opener.open(request, timeout=TIMEOUT_SECONDS) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        if 300 <= error.code < 400:
            raise GatewayTransportError("the gateway answered a redirect (%d), not followed" % error.code) from None
        try:
            return error.code, json.loads(error.read())
        except (ValueError, OSError, http.client.HTTPException):
            return error.code, {}
    except (OSError, ValueError, http.client.HTTPException) as failed:
        raise GatewayTransportError("transport: %s" % type(failed).__name__) from None


def _https(url, name):
    parts = urllib.parse.urlsplit(url) if isinstance(url, str) else None
    if parts is None or parts.scheme != "https" or not parts.hostname:
        raise ValueError("the agent gateway %s is https" % name)
    return url


class CredentialGateway:
    """One run's client."""

    def __init__(self, directory=DIR, clock=time.time, opener=None):
        config = _read_field(directory, FIELD, "no credential_gateway file", "the credential gateway is off for this run")
        self._run = config["run"]
        self._token_url = config["token_url"]
        self._call_url = config["call_url"]
        self._key, self._jwk = _run_key(config["dpop_key"])
        self._tls = _tls(config["ca_pem"])
        self._opener = opener if opener is not None else _opener(self._tls)
        self._clock = clock
        self._lock = threading.Lock()
        self._token = None
        self._expires = 0.0

    def _proof(self, url, token=None):
        return _dpop(self._key, self._jwk, url, int(self._clock()), token)

    def _post(self, url, body, headers):
        return _post_json(self._opener, url, body, headers)

    def _current_token(self):
        with self._lock:
            if self._token is None or self._clock() >= self._expires - REFRESH_BEFORE_SECONDS:
                status, answer = self._post(self._token_url, {"run": self._run}, {"DPoP": self._proof(self._token_url)})
                if status != 200:
                    raise GatewayRefused("token: %s" % answer.get("reason", status))
                self._token = answer["token"]
                self._expires = self._clock() + TOKEN_SECONDS
            return self._token

    def call(self, method, url, body=b""):
        """One provider request through the gateway: returns (provider status, response
        bytes).
        """
        token = self._current_token()
        headers = {"Authorization": "DPoP " + token, "DPoP": self._proof(self._call_url, token)}
        payload = {"method": method, "url": url}
        if body:
            payload["body"] = base64.b64encode(body).decode("ascii")
        status, answer = self._post(self._call_url, payload, headers)
        state = answer.get("state")
        if status == 200 and state == "completed":
            return answer.get("status"), base64.b64decode(answer.get("body", ""))
        if state == "unknown" or status == 504:
            raise GatewayUnknown(answer.get("reason", "unknown outcome"))
        raise GatewayRefused(answer.get("reason", "status %s" % status))


class AgentGateway:
    """One run's client of the organisation's agent gateway (its MCP route)."""

    def __init__(self, directory=DIR, clock=time.time, opener=None):
        credential = _read_field(directory, FIELD, "no credential_gateway file", "the credential gateway is off for this run")
        config = _read_field(directory, AGENT_FIELD, "no agent_gateway file", "the agent gateway is off for this run")
        self._run = config["run"]
        self._token_url = _https(config["token_url"], "token_url")
        self._url = _https(config["url"], "url")
        self._key, self._jwk = _run_key(credential["dpop_key"])
        self._tls = _tls(config["ca_pem"])
        self._opener = opener if opener is not None else _opener(self._tls)
        self._clock = clock
        self._lock = threading.Lock()
        self._token = None
        self._expires = 0.0

    def __repr__(self):
        return "<AgentGateway>"

    def _current_token(self):
        with self._lock:
            if self._token is None or self._clock() >= self._expires - REFRESH_BEFORE_SECONDS:
                proof = _dpop(self._key, self._jwk, self._token_url, int(self._clock()))
                status, answer = _post_json(self._opener, self._token_url, {"run": self._run}, {"DPoP": proof})
                if not isinstance(answer, dict):
                    answer = {}
                token = answer.get("token")
                if status != 200 or not isinstance(token, str) or not token:
                    raise GatewayRefused("token: %s" % answer.get("reason", status))
                self._token = token
                self._expires = self._clock() + TOKEN_SECONDS
            return self._token

    def request(self, body):
        """POST one MCP JSON-RPC message to the agent gateway: returns (status, response
        bytes). A refusal (403 `refused: <reason id>`) is returned, not raised; it is final.
        """
        if not isinstance(body, (bytes, bytearray)):
            raise TypeError("the body is bytes")
        token = self._current_token()
        request = urllib.request.Request(self._url, data=bytes(body), method="POST", headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        })
        try:
            try:
                with self._opener.open(request, timeout=TIMEOUT_SECONDS) as response:
                    status, answer = response.status, response.read(MAX_ANSWER_BYTES + 1)
            except urllib.error.HTTPError as error:
                if 300 <= error.code < 400:
                    raise GatewayTransportError("the gateway answered a redirect (%d), not followed" % error.code) from None
                status, answer = error.code, error.read(MAX_ANSWER_BYTES + 1)
        except (OSError, ValueError, http.client.HTTPException) as failed:
            raise GatewayTransportError("transport: %s" % type(failed).__name__) from None
        if len(answer) > MAX_ANSWER_BYTES:
            raise GatewayTransportError("the gateway's answer is over %d bytes" % MAX_ANSWER_BYTES)
        return status, answer


_AGENT = None
_AGENT_LOCK = threading.Lock()


def agent_gateway():
    """The process's one AgentGateway (its token is shared by every request)."""
    global _AGENT
    with _AGENT_LOCK:
        if _AGENT is None:
            _AGENT = AgentGateway()
        return _AGENT


_DEFAULT = None
_DEFAULT_LOCK = threading.Lock()


def client():
    """The process's one client (its token is shared by every call)."""
    global _DEFAULT
    with _DEFAULT_LOCK:
        if _DEFAULT is None:
            _DEFAULT = CredentialGateway()
        return _DEFAULT


def call(method, url, body=b""):
    """`CredentialGateway.call` on the process's one client."""
    return client().call(method, url, body)
