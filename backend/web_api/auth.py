from hashlib import sha256
from secrets import token_urlsafe
from time import time
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from fastapi.security import APIKeyCookie
from pydantic import BaseModel, EmailStr, Field, SecretStr, StringConstraints
from pwdlib import PasswordHash
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError


# ----------------------------------------------------------------------------
# 1. Set up account routes and request models
# ----------------------------------------------------------------------------

# 1.1. Return validation errors without sending the submitted password back.
class AuthRoute(APIRoute):
    def get_route_handler(self):
        route_handler = super().get_route_handler()

        async def handle(request: Request):
            try:
                return await route_handler(request)
            except RequestValidationError as exc:
                # Validation errors can otherwise echo the submitted password.
                errors = [
                    {key: error[key] for key in ("loc", "msg", "type")}
                    for error in exc.errors()
                ]
                return JSONResponse({"detail": errors}, status_code=422)

        return handle


# 1.2. Group the account routes and set the session cookie to last seven days.
router = APIRouter(tags=["accounts"], route_class=AuthRoute)
SESSION_COOKIE = "rr_session"
SESSION_SECONDS = 7 * 24 * 60 * 60
session_cookie = APIKeyCookie(name=SESSION_COOKIE, auto_error=False)
password_hasher = PasswordHash.recommended()
dummy_password_hash = password_hasher.hash(token_urlsafe())


# 1.3. Validate the fields the client sends for login and registration.
class LoginInput(BaseModel):
    email: Annotated[EmailStr, Field(max_length=255)]
    password: Annotated[SecretStr, Field(min_length=1, max_length=128)]


class RegisterInput(LoginInput):
    password: Annotated[SecretStr, Field(min_length=15, max_length=128)]
    profile_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


# 1.4. Pick the profile fields the API sends back to the client.
class Profile(BaseModel):
    user_id: int
    profile_name: str
    profile_pic_url: str | None


# ----------------------------------------------------------------------------
# 2. Check the request and find the signed-in user
# ----------------------------------------------------------------------------

# 2.1. Pull the shared engine from main.py and the session token from the cookie.
def get_engine(request: Request) -> Engine:
    return request.app.state.engine


Database = Annotated[Engine, Depends(get_engine)]
SessionToken = Annotated[str | None, Depends(session_cookie)]


# 2.2. Require a custom header for login and protected writes.
def require_action_header(x_rr_request: Annotated[str | None, Header()] = None):
    # A cross-origin HTML form cannot send a custom header. Keep browser API
    # calls on the same origin, including when using a local frontend proxy.
    if x_rr_request != "1":
        raise HTTPException(status_code=403, detail="X-RR-Request: 1 is required")


# 2.3. Store and look up a hash of the random session token in MySQL.
def hash_session_token(token: str) -> str:
    return sha256(token.encode()).hexdigest()


def get_optional_user(db: Database, token: SessionToken) -> Profile | None:
    # 2.4. Use the cookie to find a session that has not expired and pull its user.
    if token:
        with db.connect() as conn:
            user = conn.execute(
                text("""
                    SELECT u.user_id, u.profile_name, u.profile_pic_url
                    FROM UserSessions AS s
                    JOIN Users AS u ON u.user_id = s.user_id
                    WHERE s.session_hash = :session_hash AND s.expires_at > :now
                """),
                {"session_hash": hash_session_token(token), "now": int(time())},
            ).mappings().first()
        if user is not None:
            return Profile.model_validate(user)
    return None


OptionalUser = Annotated[Profile | None, Depends(get_optional_user)]


def get_current_user(user: OptionalUser) -> Profile:
    if user is None:
        raise HTTPException(status_code=401, detail="Sign in required")
    return user


# 2.5. Depends tells FastAPI to run this check before calling a protected route.
CurrentUser = Annotated[Profile, Depends(get_current_user)]


# ----------------------------------------------------------------------------
# 3. Register a new account
# ----------------------------------------------------------------------------

@router.post("/auth/register", status_code=201)
def register(account: RegisterInput, db: Database) -> Profile:
    # 3.1. Turn the submitted password into an Argon2id hash.
    password_hash = password_hasher.hash(account.password.get_secret_value())
    try:
        # 3.2. Insert the user and store the new auto-incremented user ID.
        with db.begin() as conn:
            result = conn.execute(
                text("""
                    INSERT INTO Users (email, password_hash, profile_name)
                    VALUES (:email, :password_hash, :profile_name)
                """),
                {"email": account.email, "password_hash": password_hash, "profile_name": account.profile_name},
            )
            user_id = result.lastrowid
    except IntegrityError as exc:
        # 3.3. Return 409 when MySQL rejects an email that is already registered.
        if getattr(exc.orig, "errno", None) == 1062:  # MySQL duplicate key
            raise HTTPException(status_code=409, detail="Email already registered") from exc
        raise
    return Profile(user_id=user_id, profile_name=account.profile_name, profile_pic_url=None)


# ----------------------------------------------------------------------------
# 4. Log in and create a session
# ----------------------------------------------------------------------------

@router.post("/auth/login", dependencies=[Depends(require_action_header)])
def login(credentials: LoginInput, request: Request, response: Response, db: Database, old_token: SessionToken) -> Profile:
    # 4.1. Pull the user and stored password hash using the submitted email.
    with db.connect() as conn:
        user = conn.execute(
            text("""
                SELECT user_id, profile_name, profile_pic_url, password_hash
                FROM Users
                WHERE email = :email
            """),
            {"email": credentials.email},
        ).mappings().first()

    # 4.2. Verify the password. A missing account still goes through a hash check.
    stored_hash = user["password_hash"] if user is not None else dummy_password_hash
    valid_password = password_hasher.verify(credentials.password.get_secret_value(), stored_hash)
    if user is None or not valid_password:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    # 4.3. Generate a new session token and replace the session from the old cookie.
    # Commit the new session hash before sending the token to the browser.
    token = token_urlsafe(32)
    with db.begin() as conn:
        if old_token:
            conn.execute(
                text("DELETE FROM UserSessions WHERE session_hash = :session_hash"),
                {"session_hash": hash_session_token(old_token)},
            )
        conn.execute(
            text("""
                INSERT INTO UserSessions (session_hash, user_id, expires_at)
                VALUES (:session_hash, :user_id, :expires_at)
            """),
            {
                "session_hash": hash_session_token(token),
                "user_id": user["user_id"],
                "expires_at": int(time()) + SESSION_SECONDS,
            },
        )
    # 4.4. Send the raw token in an HttpOnly cookie. The browser sends it back later.
    response.headers["Cache-Control"] = "no-store"
    response.set_cookie(
        SESSION_COOKIE, token, max_age=SESSION_SECONDS, httponly=True,
        secure=request.url.scheme == "https", samesite="lax",
    )
    return Profile.model_validate(user)


# ----------------------------------------------------------------------------
# 5. Log out or show the current user's profile
# ----------------------------------------------------------------------------

@router.post("/auth/logout", status_code=204, dependencies=[Depends(require_action_header)])
def logout(request: Request, response: Response, db: Database, token: SessionToken):
    # 5.1. Delete the session from MySQL and clear the browser cookie.
    if token:
        with db.begin() as conn:
            conn.execute(
                text("DELETE FROM UserSessions WHERE session_hash = :session_hash"),
                {"session_hash": hash_session_token(token)},
            )
    response.delete_cookie(
        SESSION_COOKIE, httponly=True, secure=request.url.scheme == "https", samesite="lax",
    )


# 5.2. Return the profile pulled by the CurrentUser dependency.
@router.get("/me")
def get_profile(response: Response, user: CurrentUser) -> Profile:
    response.headers["Cache-Control"] = "no-store"
    return user
