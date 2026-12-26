from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.views import exception_handler


class Problem(APIException):
    """A refusal the app can act on: `code` is fixed, `detail` is for the person to read."""

    def __init__(self, code, detail, status_code=status.HTTP_400_BAD_REQUEST, **extra):
        super().__init__(detail, code)
        self.status_code = status_code
        self.extra = extra


class Conflict(Problem):
    def __init__(self, code, detail, **extra):
        super().__init__(code, detail, status.HTTP_409_CONFLICT, **extra)


def api_exception_handler(error, context):
    response = exception_handler(error, context)
    if response is not None and isinstance(response.data, dict) and "detail" in response.data:
        codes = error.get_codes() if isinstance(error, APIException) else None
        response.data["code"] = codes if isinstance(codes, str) else "not_found" if response.status_code == 404 else "refused"
        response.data.update(getattr(error, "extra", {}))
    return response
