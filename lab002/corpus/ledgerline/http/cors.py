"""Cross origin resource sharing headers for the dashboard and docs site."""
ALLOWED_ORIGINS = {"https://dashboard.ledgerline.example", "https://docs.ledgerline.example"}
ALLOWED_HEADERS = "Authorization, Content-Type, Idempotency-Key"
PREFLIGHT_MAX_AGE_S = 600


def cors_headers(origin, method):
    if origin not in ALLOWED_ORIGINS:
        return {}
    headers = {
        "Access-Control-Allow-Origin": origin,
        "Vary": "Origin",
        "Access-Control-Allow-Credentials": "true",
    }
    if method == "OPTIONS":
        headers["Access-Control-Allow-Methods"] = "GET, POST, PATCH, DELETE"
        headers["Access-Control-Allow-Headers"] = ALLOWED_HEADERS
        headers["Access-Control-Max-Age"] = str(PREFLIGHT_MAX_AGE_S)
    return headers
