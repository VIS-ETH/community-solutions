import json
import logging
import re
import urllib.request
from datetime import UTC, datetime
from secrets import token_hex
from typing import cast
from urllib.parse import urlencode

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponseRedirect, JsonResponse
from django.http.request import HttpRequest
from django.urls import Resolver404, resolve
from jwcrypto.jwk import JWKSet
from jwcrypto.jws import InvalidJWSObject, InvalidJWSOperation, InvalidJWSSignature
from jwcrypto.jwt import JWT, JWTMissingKey

from frontend import views as frontend_views
from mandates.models import Mandate
from myauth.claims import has_access, is_global_admin
from myauth.models import MyUser, Profile
from util.func_cache import cache

logger = logging.getLogger(__name__)


class AuthHttpRequest(HttpRequest):
    simulate_nonadmin: bool
    is_admin: bool
    user: MyUser | None  # ty: ignore[invalid-attribute-override]


@cache(60)
def get_key_set():
    """Returns a `JWKSet` object that is populated using the keys at the `settings.OIDC_JWKS_URL`
    url. The returned object will be cached to prevent loading the jwks on every request.

    Returns:
        JWKSet: Cached JWK set
    """
    with urllib.request.urlopen(settings.OIDC_JWKS_URL) as res:
        json_data = res.read()
    key_set = JWKSet.from_json(json_data)

    return key_set


class InvalidTokenException(Exception):
    pass


def decode_id_token(encoded):
    token = JWT()
    token.deserialize(encoded, get_key_set())
    claims = token.claims
    if type(claims) is str:
        claims = json.loads(claims)

    audience = claims.get("aud")
    if not isinstance(audience, list):
        audience = [audience]
    if settings.OAUTH2_CLIENT_ID not in audience:
        raise InvalidTokenException("Issued for another client")
    if claims.get("azp", settings.OAUTH2_CLIENT_ID) != settings.OAUTH2_CLIENT_ID:
        raise InvalidTokenException("Issued to another client")

    now = datetime.now(UTC).timestamp()
    if "exp" in claims and claims["exp"] < now:
        raise InvalidTokenException("Expired")
    if "nbf" in claims and claims["nbf"] > now + 30:
        raise InvalidTokenException("Not before invalid")
    return claims


def generate_unique_username(preferred_username):
    if not re.fullmatch(
        r"[\w.@+-]{1,140}", preferred_username
    ) or preferred_username in {".", ".."}:
        preferred_username = f"user-{token_hex(4)}"

    def exists(username):
        return MyUser.objects.filter(username=username).exists()

    if not exists(preferred_username):
        return preferred_username
    suffix = 0
    while exists(preferred_username + str(suffix)):
        suffix += 1
    return preferred_username + str(suffix)


def get_or_create_user(claims):
    def text(name):
        value = claims.get(name)
        return value.strip()[:150] if isinstance(value, str) else ""

    sub = claims["sub"]
    username = text("preferred_username")
    first_name = text("given_name")
    last_name = text("family_name")

    user = MyUser.objects.filter(profile__sub=sub).first()
    if user is None:
        # Accounts from before profiles existed
        user = MyUser.objects.filter(username=username, profile__isnull=True).first()
        if user is None:
            user = MyUser.objects.create(
                username=generate_unique_username(username),
                first_name=first_name,
                last_name=last_name,
            )
        Profile.objects.create(user=user, sub=sub)
        return user

    first_name = first_name or user.first_name
    last_name = last_name or user.last_name
    if (first_name, last_name) != (user.first_name, user.last_name):
        user.first_name = first_name
        user.last_name = last_name
        user.save()
    return user


def add_auth(request: HttpRequest):
    request = cast(AuthHttpRequest, request)
    request.user = None
    request.is_admin = False
    headers = request.headers
    request.simulate_nonadmin = "SimulateNonAdmin" in headers

    encoded: str | None = None

    if "Authorization" in headers:
        auth = headers["Authorization"]
        if not auth.startswith("Bearer "):
            return
        # auth.split(" ") is guaranteed to have at least two elements because
        # auth starts with "Bearer "
        encoded = auth.split(" ")[1]

    # Auth header takes preference over cookie
    if encoded is None and "id_token" in request.COOKIES:
        encoded = request.COOKIES["id_token"]

    if encoded is not None:
        claims = decode_id_token(encoded)
        if not has_access(claims):
            raise PermissionDenied("Access denied.")

        with transaction.atomic():
            user = get_or_create_user(claims)
            if (
                user.username in settings.BANNED_USERS
                or claims.get("preferred_username") in settings.BANNED_USERS
            ):
                raise PermissionDenied("User is banned.")
            if Mandate.user_has_any_nongrace_overdue_mandates(user.username):
                raise PermissionDenied("User has overdue mandates.")

        request.user = user
        request.is_admin = settings.IS_PREVIEW or is_global_admin(claims)


def is_blockable_page(request: HttpRequest):
    try:
        match = resolve(request.path_info)
    except Resolver404:
        return False
    return match.func is frontend_views.index and match.url_name != "blocked"


def blocked_response(request: HttpRequest, reason: str):
    path = request.path_info
    if path.startswith("/api/") and not path.startswith("/api/auth/"):
        return JsonResponse({"err": reason}, status=403)
    if is_blockable_page(request):
        return HttpResponseRedirect(f"/blocked/?{urlencode({'reason': reason})}")
    return None


def AuthenticationMiddleware(get_response):
    def middleware(request: HttpRequest):
        block_reason: None | str = None

        try:
            add_auth(request)
        except InvalidJWSSignature:
            logger.warning("invalid jws signature detected")

        except InvalidJWSObject:
            logger.warning("invalid jws object detected")

        except InvalidJWSOperation:
            logger.warning("invalid jws operation detected")

        except JWTMissingKey:
            logger.warning("jwt missing key detected")

        except InvalidTokenException as err:
            logger.info("invalid token: %s", err)

        except PermissionDenied as err:
            logger.warning("permission denied: %s", err)
            block_reason = str(err)
        except Exception as e:
            logger.error(e, stack_info=True, exc_info=True)

        if block_reason is not None:
            response = blocked_response(request, block_reason)
            if response is not None:
                return response

        return get_response(request)

    return middleware
