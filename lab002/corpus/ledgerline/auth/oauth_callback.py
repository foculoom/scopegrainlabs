"""Authorization code exchange for the Sign in with Partner button."""
import hashlib
import base64
import json
import urllib.parse
import urllib.request

TOKEN_ENDPOINT = "https://partner.example/oauth/token"


def pkce_challenge(verifier):
    digest = hashlib.sha256(verifier.encode()).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


def handle_callback(params, saved_state, verifier, client_id, redirect_uri):
    if params.get("state") != saved_state:
        raise PermissionError("state parameter does not match the login attempt")
    if "error" in params:
        raise PermissionError(params["error"])
    body = urllib.parse.urlencode({
        "grant_type": "authorization_code",
        "code": params["code"],
        "redirect_uri": redirect_uri,
        "client_id": client_id,
        "code_verifier": verifier,
    }).encode()
    req = urllib.request.Request(TOKEN_ENDPOINT, data=body, method="POST")
    with urllib.request.urlopen(req, timeout=10) as resp:
        grant = json.load(resp)
    return {"access_token": grant["access_token"], "expires_in": grant.get("expires_in", 3600)}
