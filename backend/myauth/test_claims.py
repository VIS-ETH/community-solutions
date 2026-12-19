import os
import subprocess
import sys
from base64 import urlsafe_b64encode
from hashlib import sha256
from time import time
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.conf import settings
from django.test import SimpleTestCase, override_settings
from jwcrypto.jwt import JWT

from myauth.claims import claim_values, has_access, is_global_admin
from myauth.models import MyUser, Profile
from testing.tests import ComsolTest, key


def id_token(**claims):
    claims = {
        "aud": "test-client",
        "sub": "claims-user",
        "exp": int(time()) + 300,
        "home_organization": "ethz.ch",
        "preferred_username": "claimsuser",
        "given_name": "Claims",
        "family_name": "User",
    } | claims
    token = JWT(
        header={"alg": "RS256", "typ": "JWT", "kid": key.key_id},
        claims={name: value for name, value in claims.items() if value is not None},
    )
    token.make_signed_token(key)
    return token.serialize()


@override_settings(OAUTH2_CLIENT_ID="my.client")
class TestClaimValues(SimpleTestCase):
    def test_reads_strings_lists_and_paths(self):
        claims = {
            "org": "a",
            "groups": ["a", "b"],
            "resource_access": {"my.client": {"roles": ["admin"]}},
            "https://example.org/role": "admin",
        }
        for name, expected in [
            ("org", {"a"}),
            ("groups", {"a", "b"}),
            ("resource_access.{client_id}.roles", {"admin"}),
            ("https://example.org/role", {"admin"}),
        ]:
            with self.subTest(name):
                self.assertEqual(claim_values(claims, name), expected)

    def test_missing_or_malformed_claims_have_no_values(self):
        claims = {"a": {"b": "c"}, "number": 1, "mixed": ["admin", 1], "null": None}
        for name in ["", "missing", "a", "a.b.c", "a.x", "number", "mixed", "null"]:
            with self.subTest(name):
                self.assertEqual(claim_values(claims, name), set())

    def test_email_must_be_verified(self):
        for verified, expected in [
            (True, {"a@example.org"}),
            (False, set()),
            ("true", set()),
            (None, set()),
        ]:
            claims = {"email": "a@example.org", "email_verified": verified}
            with self.subTest(verified=verified):
                self.assertEqual(claim_values(claims, "email"), expected)

    @override_settings(OIDC_ACCESS_CLAIM="", OIDC_ACCESS_VALUES=set())
    def test_no_access_claim_lets_everyone_in(self):
        self.assertTrue(has_access({}))

    @override_settings(OIDC_ACCESS_CLAIM="org", OIDC_ACCESS_VALUES={"a", "b"})
    def test_access_needs_an_exact_match(self):
        self.assertTrue(has_access({"org": "b"}))
        self.assertFalse(has_access({"org": "ab"}))
        self.assertFalse(has_access({}))

    @override_settings(OIDC_ADMIN_CLAIM="", OIDC_ADMIN_VALUES=set())
    def test_no_admin_claim_makes_nobody_admin(self):
        self.assertFalse(is_global_admin({"": "admin", "roles": ["admin"]}))


class TestClaimSettings(SimpleTestCase):
    def load_settings(self, **env):
        base = {
            name: value
            for name, value in os.environ.items()
            if not name.startswith("OIDC_") and name != "ALLOWED_HOMEORGS"
        }
        return subprocess.run(
            [sys.executable, "-c", "import backend.settings"],
            cwd=settings.BASE_DIR,
            env=base | env,
            capture_output=True,
            text=True,
        )

    def test_incomplete_rules_stop_startup(self):
        for env in [
            {"OIDC_ACCESS_CLAIM": "org"},
            {"OIDC_ACCESS_VALUES": "a"},
            {"OIDC_ADMIN_CLAIM": "roles"},
            {"OIDC_ADMIN_VALUES": "admin"},
            {"ALLOWED_HOMEORGS": "ethz.ch"},
        ]:
            with self.subTest(env):
                result = self.load_settings(**env)
                self.assertIn("ImproperlyConfigured", result.stderr)

    def test_complete_rules_load(self):
        for env in [{}, {"OIDC_ACCESS_CLAIM": "org", "OIDC_ACCESS_VALUES": "a, b"}]:
            with self.subTest(env):
                result = self.load_settings(**env)
                self.assertEqual(result.returncode, 0, result.stderr)


class TestIdToken(ComsolTest):
    def setUpLogin(self):
        self.login_as(None)

    def me(self, **claims):
        self.client.cookies["id_token"] = id_token(**claims)
        return self.client.get("/api/auth/me/").json()

    def test_access_and_admin(self):
        self.assertFalse(self.me()["isAdmin"])
        roles = {"test-client": {"roles": ["admin"]}}
        self.assertTrue(self.me(resource_access=roles)["isAdmin"])
        roles = {"other": {"roles": ["admin"]}}
        me = self.me(resource_access=roles)
        self.assertTrue(me["loggedin"])
        self.assertFalse(me["isAdmin"])

    def test_denied_without_access(self):
        for org in ["example.org", None]:
            with self.subTest(org):
                self.assertFalse(self.me(home_organization=org)["loggedin"])
                res = self.client.get("/api/notification/unreadcount/")
                self.assertEqual(res.status_code, 403)
        self.assertFalse(Profile.objects.filter(sub="claims-user").exists())

    def test_audience(self):
        self.assertTrue(self.me(aud=["other", "test-client"])["loggedin"])
        for aud in ["other", "my-test-client", ["other"], None]:
            with self.subTest(aud):
                self.assertFalse(self.me(aud=aud)["loggedin"])

    def test_authorized_party(self):
        self.assertTrue(self.me(azp="test-client")["loggedin"])
        self.assertFalse(self.me(aud=["test-client"], azp="other")["loggedin"])

    def test_expired(self):
        self.assertFalse(self.me(exp=int(time()) - 5)["loggedin"])

    def test_access_token_cookie_is_ignored(self):
        self.client.cookies["access_token"] = id_token()
        self.assertFalse(self.client.get("/api/auth/me/").json()["loggedin"])

    def test_profile_claims_are_optional(self):
        me = self.me(preferred_username=None, given_name=None, family_name=None)
        username = me["user"]["username"]
        self.assertRegex(username, r"^user-[0-9a-f]+$")
        self.assertEqual(me["user"]["display_name"], username)
        me = self.me(preferred_username=None)
        self.assertEqual(me["user"]["username"], username)
        self.assertEqual(me["user"]["display_name"], "Claims User")
        me = self.me(given_name=None, family_name=None)
        self.assertEqual(me["user"]["display_name"], "Claims User")

    def test_unusable_username_is_replaced(self):
        for i, name in enumerate(["a/b", "..", "", " ", "x" * 151, 5]):
            with self.subTest(name):
                me = self.me(sub=f"unusable-{i}", preferred_username=name)
                self.assertRegex(me["user"]["username"], r"^user-[0-9a-f]+$")

    def test_taken_username_gets_a_new_account(self):
        first = self.me(sub="first")
        second = self.me(sub="second")
        self.assertEqual(first["user"]["username"], "claimsuser")
        self.assertTrue(second["loggedin"])
        self.assertNotEqual(second["user"]["username"], "claimsuser")

    def test_account_without_profile_is_linked(self):
        user = MyUser.objects.create(username="claimsuser")
        self.assertEqual(self.me()["user"]["username"], "claimsuser")
        self.assertEqual(Profile.objects.get(sub="claims-user").user.pk, user.pk)

    @override_settings(BANNED_USERS=["claimsuser"])
    def test_banned(self):
        self.assertFalse(self.me()["loggedin"])
        self.assertFalse(MyUser.objects.filter(username="claimsuser").exists())

    @override_settings(BANNED_USERS=["claimsuser"])
    def test_ban_survives_username_changes(self):
        with override_settings(BANNED_USERS=[]):
            self.me()
        for name in ["renamed", None]:
            with self.subTest(name):
                self.assertFalse(self.me(preferred_username=name)["loggedin"])


class TestTokenFlow(ComsolTest):
    def setUpLogin(self):
        self.login_as(None)

    def callback(self, **tokens):
        login = self.client.get("/api/auth/login?rd=/faq")
        self.assertEqual(login.status_code, 302)
        query = parse_qs(urlsplit(login["Location"]).query)
        with patch("myauth.api.requests.post") as post:
            token_response = post.return_value.__enter__.return_value
            token_response.json.return_value = {"token_type": "Bearer"} | tokens
            return self.client.get(
                "/api/auth/callback", {"code": "code", "state": query["state"][0]}
            )

    def refresh(self, **tokens):
        self.client.cookies["refresh_token"] = "refresh"
        with patch("myauth.api.requests.post") as post:
            token_response = post.return_value.__enter__.return_value
            token_response.status_code = 200
            token_response.json.return_value = {"token_type": "Bearer"} | tokens
            return self.client.get("/api/auth/refresh")

    @override_settings(OIDC_SCOPES="openid email")
    def test_scopes_are_configured_by_the_server(self):
        login = self.client.get("/api/auth/login?scope=other")
        query = parse_qs(urlsplit(login["Location"]).query)
        self.assertEqual(query["scope"], ["openid email"])

    def test_pkce(self):
        challenges = []
        for _ in range(2):
            login = self.client.get("/api/auth/login")
            query = parse_qs(urlsplit(login["Location"]).query)
            verifier = login.cookies["pkce_verifier"]
            self.assertTrue(verifier["httponly"])
            self.assertNotIn(verifier.value, login["Location"])
            self.assertRegex(verifier.value, r"^[\w-]{43,128}$")
            self.assertEqual(query["code_challenge_method"], ["S256"])
            digest = sha256(verifier.value.encode()).digest()
            challenge = urlsafe_b64encode(digest).decode().rstrip("=")
            self.assertEqual(query["code_challenge"], [challenge])
            challenges.append(challenge)
        self.assertNotEqual(*challenges)

        with patch("myauth.api.requests.post") as post:
            token_response = post.return_value.__enter__.return_value
            token_response.json.return_value = {
                "token_type": "Bearer",
                "id_token": id_token(),
            }
            res = self.client.get(
                "/api/auth/callback", {"code": "code", "state": query["state"][0]}
            )
        self.assertEqual(post.call_args.kwargs["data"]["code_verifier"], verifier.value)
        self.assertEqual(res.cookies["pkce_verifier"].value, "")

    def test_callback_without_verifier_fails(self):
        login = self.client.get("/api/auth/login")
        query = parse_qs(urlsplit(login["Location"]).query)
        del self.client.cookies["pkce_verifier"]
        with patch("myauth.api.requests.post") as post:
            res = self.client.get(
                "/api/auth/callback", {"code": "code", "state": query["state"][0]}
            )
        self.assertEqual(res.status_code, 400)
        post.assert_not_called()

    def test_opaque_access_token(self):
        exp = int(time()) + 300
        res = self.callback(access_token="opaque", id_token=id_token(exp=exp))
        self.assertEqual(res.status_code, 302)
        self.assertEqual(res["Location"], "/faq")
        self.assertNotIn("access_token", res.cookies)
        self.assertTrue(res.cookies["id_token"]["httponly"])
        self.assertEqual(float(res.cookies["token_expires"].value), exp)
        self.assertTrue(self.client.get("/api/auth/me/").json()["loggedin"])

    def test_denied_user_is_not_signed_in(self):
        res = self.callback(id_token=id_token(home_organization="example.org"))
        self.assertTrue(res["Location"].startswith("/blocked/?"))
        self.assertNotIn("id_token", res.cookies)

    def test_unusable_token_is_not_stored(self):
        for tokens in [
            {"access_token": id_token()},
            {"id_token": "opaque"},
            {"id_token": id_token(aud="other")},
            {"id_token": id_token(exp=None)},
        ]:
            with self.subTest(tokens):
                res = self.callback(**tokens)
                self.assertEqual(res.status_code, 500)
                self.assertNotIn("id_token", res.cookies)

    def test_refresh(self):
        res = self.refresh(id_token=id_token(), refresh_token="new")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.cookies["refresh_token"].value, "new")
        self.assertTrue(self.client.get("/api/auth/me/").json()["loggedin"])

    def test_refresh_without_id_token_fails(self):
        res = self.refresh(access_token="opaque")
        self.assertEqual(res.status_code, 403)
        self.assertNotIn("token_expires", res.cookies)
