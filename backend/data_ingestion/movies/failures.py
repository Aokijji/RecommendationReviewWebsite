from requests.exceptions import HTTPError
from sqlalchemy.exc import DBAPIError


def failure_details(error):
    # 1. Save the error type and known status codes without copying the request or SQL.
    failure = {"error_type": type(error).__name__}
    if isinstance(error, HTTPError) and error.response is not None:
        failure["http_status"] = error.response.status_code
    if isinstance(error, DBAPIError):
        error_code = getattr(error.orig, "errno", None)
        if isinstance(error_code, int):
            failure["mysql_error"] = error_code
    return failure
