from http.cookies import CookieError, SimpleCookie

from robyn import Request, Response

from config.settings import settings


def session_id(request: Request) -> str | None:
    header = request.headers.get("cookie")
    if header is None:
        return None
    cookie = SimpleCookie()
    try:
        cookie.load(header)
    except CookieError:
        return None
    morsel = cookie.get(settings.SESSION_COOKIE_NAME)
    return morsel.value if morsel is not None else None


def set_session(response: Response, session_id: str) -> None:
    response.set_cookie(
        settings.SESSION_COOKIE_NAME,
        session_id,
        path="/",
        max_age=settings.SESSION_TTL_SECONDS,
        secure=True,
        http_only=True,
        same_site="Lax",
    )


def clear_session(response: Response) -> None:
    response.set_cookie(
        settings.SESSION_COOKIE_NAME,
        "",
        path="/",
        max_age=0,
        secure=True,
        http_only=True,
        same_site="Lax",
    )
