from rest_framework.response import Response
from rest_framework.views import exception_handler


def api_exception_handler(exc, context):
    """Return consistent JSON error payloads across all DRF endpoints."""
    response = exception_handler(exc, context)
    if response is None:
        return None

    data = response.data
    if isinstance(data, dict) and "detail" in data and len(data) == 1:
        detail = str(data["detail"])
        errors = None
    else:
        detail = "Validation failed" if response.status_code == 400 else "Request failed"
        errors = data

    payload = {
        "error": {
            "status": response.status_code,
            "message": detail,
        }
    }
    if errors is not None:
        payload["error"]["details"] = errors

    return Response(payload, status=response.status_code, headers=response.headers)
