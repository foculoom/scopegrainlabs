"""Attach a request id to every request and response for log correlation."""
import contextvars
import re
import uuid

REQUEST_ID_HEADER = "X-Request-Id"
_VALID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")
current_request_id = contextvars.ContextVar("current_request_id", default="-")


def assign(request):
    incoming = request.headers.get(REQUEST_ID_HEADER, "")
    rid = incoming if _VALID.match(incoming) else uuid.uuid4().hex
    current_request_id.set(rid)
    request.request_id = rid
    return rid


def add_response_header(response, rid):
    response.headers[REQUEST_ID_HEADER] = rid
    return response
