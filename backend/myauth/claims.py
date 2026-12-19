from django.conf import settings


def claim_values(claims, name):
    value = claims.get(name)
    if value is None:
        value = claims
        for part in name.split("."):
            if not isinstance(value, dict):
                return set()
            value = value.get(
                settings.OAUTH2_CLIENT_ID if part == "{client_id}" else part
            )

    # Anyone can enter someone else's address until the provider verified it.
    if name == "email" and claims.get("email_verified") is not True:
        return set()
    if isinstance(value, str):
        return {value}
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return set(value)
    return set()


def has_access(claims):
    if not settings.OIDC_ACCESS_CLAIM:
        return True
    return bool(
        claim_values(claims, settings.OIDC_ACCESS_CLAIM) & settings.OIDC_ACCESS_VALUES
    )


def is_global_admin(claims):
    return bool(
        claim_values(claims, settings.OIDC_ADMIN_CLAIM) & settings.OIDC_ADMIN_VALUES
    )
