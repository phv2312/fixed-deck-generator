# Security

Add security when you design an endpoint, not after it works. The principle is in [design-principles.md](../common/design-principles.md). Authentication and permission dependencies are in [fastapi.md](./fastapi.md). The rules for secrets in logs are in [logging.md](../python/logging.md).

## Input validation

Validate each input at the boundary. Inside the service, trust the types.

- Give each request field a type and a limit. Strings get `max_length`. Lists get `max_length`. Numbers get a range. Use `Field(...)` or `Annotated` constraints.
- Forbid unknown fields with `extra="forbid"`. See [fastapi.md](./fastapi.md).
- Use a specific type when one exists: `UUID`, `EmailStr`, `HttpUrl`, an `Enum`, or a `Literal`.
- Set a maximum size for the request body at the reverse proxy or the server.
- For an upload, check the size, the content type, and the file signature. Do not trust the file name. Create a new name for the stored file.
- Treat each value that comes from outside the process as untrusted: a request, a file, a webhook, a message, and the output of an LLM. Validate it before you store it or act on it.

## Injection and unsafe input

- Build SQL with the ORM or with bound parameters. Never put a value into SQL text with an f-string or `format`.
- Do not give user input to a shell. When you must run a process, give a list of arguments to `subprocess.run`, not a string with `shell=True`.
- Render HTML with autoescape on. See [templates.md](../python/templates.md).
- Do not open a path that a user gave. Map the input to a key, and build the path in the code.
- Never load untrusted data with `pickle` or `yaml.load`. Use `json`, or `yaml.safe_load`. Parse untrusted XML with `defusedxml`.

### Server-side request forgery

When the server fetches a URL that a user gave:

- Allow only `https`, and only the hosts that the feature needs, when the feature permits a list.
- Resolve the host. Reject a private, loopback, or link-local address, for example `10.0.0.0/8`, `127.0.0.1`, or `169.254.169.254`.
- Turn off redirects, or check each redirect target with the same rules.
- Connect to the address that you checked, not to a new DNS answer. With httpx this needs a custom transport. When that is too much work, use an egress proxy that blocks internal addresses.

## Authentication

- Hash each password with argon2 or bcrypt. Never store a password, and never use a fast hash such as SHA-256 for it.
- Validate each token: the signature, an allowed `alg` (never `none`), `exp`, `iss`, and `aud`.
- Compare secrets, tokens, and webhook signatures with `hmac.compare_digest`. A normal `==` can leak the value through time.
- Return the same error for a wrong user name and a wrong password.
- Limit the rate of login, password reset, and other authentication endpoints, for each account and for each client address.
- When the session is in a cookie, set `HttpOnly`, `Secure`, and `SameSite`, and protect each state-changing request against CSRF. A bearer token in the `Authorization` header needs no CSRF protection.

## Authorization

- Check the permission in a dependency for each protected route. See [fastapi.md](./fastapi.md).
- Check ownership in the service. A valid id is not a permission. Load the resource with the id of the user or the tenant in the query.
- Return 404 for a resource that the user cannot read. Then the response does not show that the resource exists. Return 403 when the user can read the resource but cannot do the action.

## Least privilege

- Give the service a database role that can only read and write its own tables. Give the migrations a different role that can change the schema.
- Give each cloud credential only the actions and the resources that the service uses. For example, give storage access to one bucket and one prefix, not to all buckets.
- Run the service as a user that is not root.
- Give each environment its own credentials. Never use a production credential in development or in tests.

## Secrets

Settings and `SecretStr` are in [modular-design.md](../python/modular-design.md#settings) and [logging.md](../python/logging.md). These rules add to them:

- Call `get_secret_value()` only where the code gives the secret to a client, usually in the Container.
- Put an `.env.example` file with each variable name and no real value in version control. Never put an `.env` file in version control.
- In production, inject the secrets from a secret manager into the environment. Do not write them in a file in the image.
- Load each secret at startup, so that a restart loads a rotated value.
- When a secret is in a commit, rotate it. Removing the commit is not sufficient.

## Transport and browser

- Serve only HTTPS outside the local machine. Send `Strict-Transport-Security`.
- Send `X-Content-Type-Options: nosniff` on each response.
- List the allowed CORS origins explicitly. Do not use `*` with credentials.
- Never send a token in a URL or a query parameter. See [api-contract.md](../common/api-contract.md).
- Do not put a secret, a token, or personal data in a URL. URLs go into access logs.

## Errors

- Do not send a stack trace, a SQL statement, or a file path to the client. The error handlers of [errors.md](./errors.md) return the error body only.

## Dependencies

- Pin each dependency in the lock file.
- Run a vulnerability scanner in CI, for example `uvx pip-audit`. Fix or document each high finding.

## Checklist

- [ ] Does each request field have a type and a limit?
- [ ] Does each query that returns user data filter by the user or the tenant?
- [ ] Is each SQL value a bound parameter?
- [ ] Does each fetch of a user URL reject internal addresses and unchecked redirects?
- [ ] Are passwords hashed with argon2 or bcrypt, and are tokens fully validated?
- [ ] Do the authentication endpoints have a rate limit?
- [ ] Is each secret absent from version control and from URLs?
- [ ] Does the database role of the service lack schema permissions?
- [ ] Are the CORS origins an explicit list?
