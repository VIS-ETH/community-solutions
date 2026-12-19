# VSETH login

`home_organization` and the client roles have to be in the ID token. In Keycloak, enable _Add to ID token_ for their mappers.

## Local development

Create `mise.local.toml` in the repository root. Git ignores it. Ask the CAT team for the client secret.

```toml
[env]
SIP_AUTH_OIDC_CLIENT_ID = "vis_cat_staging_community_solutions_oidc"
SIP_AUTH_OIDC_CLIENT_SECRET = "<client secret>"
SIP_AUTH_OIDC_AUTH_ENDPOINT = "https://auth.vseth.ethz.ch/auth/realms/VSETH/protocol/openid-connect/auth"
SIP_AUTH_OIDC_TOKEN_ENDPOINT = "https://auth.vseth.ethz.ch/auth/realms/VSETH/protocol/openid-connect/token"
OIDC_JWKS_URL = "https://auth.vseth.ethz.ch/auth/realms/VSETH/protocol/openid-connect/certs"
OIDC_ACCESS_CLAIM = "home_organization"
OIDC_ACCESS_VALUES = "ethz.ch"
OIDC_ADMIN_CLAIM = "resource_access.{client_id}.roles"
OIDC_ADMIN_VALUES = "admin"
```

Then restart the backend.

## Deployment

[`sip.yml`](../sip.yml) contains the VSETH settings. To only let in ETH members, also set
`OIDC_ACCESS_CLAIM=home_organization` and `OIDC_ACCESS_VALUES=ethz.ch`. This replaces `ALLOWED_HOMEORGS`.
