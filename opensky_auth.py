
import time
import requests

from database import get_setting


TOKEN_URL = (
    "https://auth.opensky-network.org/auth/realms/"
    "opensky-network/protocol/openid-connect/token"
)

TOKEN_REFRESH_MARGIN = 60

_cached_token = None
_token_expiry = 0


def get_access_token():
    """Return a valid cached OpenSky OAuth2 access token."""

    global _cached_token, _token_expiry

    if _cached_token and time.time() < (
        _token_expiry - TOKEN_REFRESH_MARGIN
    ):
        return _cached_token

    client_id = get_setting("OPENSKY_CLIENT_ID")
    client_secret = get_setting("OPENSKY_CLIENT_SECRET")

    if not client_id or not client_secret:
        raise RuntimeError(
            "OpenSky OAuth2 credentials are missing. "
            "Configure OPENSKY_CLIENT_ID and "
            "OPENSKY_CLIENT_SECRET."
        )

    response = requests.post(
        TOKEN_URL,
        data={
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
        },
        timeout=(10, 20),
    )

    response.raise_for_status()

    token_data = response.json()

    _cached_token = token_data["access_token"]
    _token_expiry = time.time() + int(
        token_data.get("expires_in", 1800)
    )

    return _cached_token


def get_opensky_response(url, timeout=30, headers=None):
    """Fetch OpenSky data using OAuth2 authentication."""

    global _cached_token, _token_expiry

    request_headers = dict(headers or {})
    request_headers["Authorization"] = (
        f"Bearer {get_access_token()}"
    )

    response = requests.get(
        url,
        timeout=timeout,
        headers=request_headers,
    )

    # Refresh the token once if OpenSky rejects it.
    if response.status_code == 401:
        _cached_token = None
        _token_expiry = 0

        request_headers["Authorization"] = (
            f"Bearer {get_access_token()}"
        )

        response = requests.get(
            url,
            timeout=timeout,
            headers=request_headers,
        )

    response.raise_for_status()

    return response
