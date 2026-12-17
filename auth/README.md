# Issue RSA private key + public key pair

Authentication uses OAuth2 Password Flow (`OAuth2PasswordBearer`) with asymmetric `RS256` JWT tokens and `bcrypt` password hashing.

#### Setup

```shell
mkdir certs
cd certs
```

```shell
# Generate an RSA private key, of size 2048
openssl genrsa -out private.pem 2048
```

```shell
# Extract the public key from the key pair, which can be used in a certificate
openssl rsa -in private.pem -outform PEM -pubout -out public.pem
```

`certs/` is gitignored. JWT settings live in `JWTConfig` in [core/config.py](../core/config.py) and can be overridden via `.env` (`APP_CONFIG__AUTH_JWT__*`):

- `private_key_path`: `certs/private.pem` (signs tokens)
- `public_key_path`: `certs/public.pem` (verifies tokens)
- `algorithm`: `RS256`
- `ttl_minutes`: `15` (access token lifetime)

#### Flow and endpoints

- `POST /api/users/` - open registration endpoint (`UserCreateDTO` takes plaintext `password`, 8-72 chars; `create_user` in [api/crud/users.py](../api/crud/users.py) hashes it with `bcrypt` into `User.password_hash`)
- `POST /api/auth/login` - login via `application/x-www-form-urlencoded` form (`username` and `password`); `username` accepts either `email` or `nickname`; returns `TokenInfo` (`access_token`, `token_type: "Bearer"`)
- `GET /api/auth/me` - returns the authenticated user (`UserResponseDTO`)
- Protected routes require the `Authorization: Bearer <access_token>` header

#### Using auth in routes

Reuse the dependencies from [api/dependencies.py](../api/dependencies.py):

- `CurrentUserId` (`int`) - validates the JWT, checks that the user exists in DB, and returns `user.id` (use `_: CurrentUserId` when you only need to require auth)
- `CurrentAuthUser` (`User`) - returns the full `User` ORM object
- `CurrentTokenPayload` (`dict`) - returns the decoded JWT payload (`sub`, `email`, `iat`, `exp`)
- `ValidatedAuthUser` (`User`) - validates login form credentials (used in [api/routes/auth_routes.py](../api/routes/auth_routes.py))
- `raise_forbidden()` - raises `403 Forbidden` when checking resource ownership

Example:

```python
from api.dependencies import CurrentUserId, SessionDependency, TaskById, raise_forbidden


@router.delete('/{task_id}/', status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(
    session: SessionDependency,
    task: TaskById,
    user_id: CurrentUserId,
) -> None:
    if task.creator_id != user_id:
        raise_forbidden()
    await crud.delete_task(session=session, task=task)
```

#### Swagger UI authorization

1. Create a user via `POST /api/users/`:

```json
{
  "name": "Ivan",
  "nickname": "ivan_dev",
  "phone_number": null,
  "email": "ivan@example.com",
  "timezone": "Etc/UTC",
  "password": "my_strong_password"
}
```

2. Open `Authorize` in Swagger UI (`/docs`).
3. Fill only `username` (`email` or `nickname`) and `password`, then click `Authorize` and `Close`.

Notes:

- Leave `client_id`, `client_secret`, and `Client credentials location` untouched - they are part of the standard OAuth2 form in Swagger UI and are not used by Trackly
- Access tokens expire after 15 minutes (`ttl_minutes`); when protected routes return `401`, log out in `Authorize` and sign in again

Structure:

```text
auth/
├── utils/
│   ├── jwt_utils.py
│   └── password.py
├── token_dto.py
├── README.md
└── __init__.py
```

References:

- [FastAPI OAuth2 + JWT](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [PyJWT RS256](https://pyjwt.readthedocs.io/en/latest/usage.html#encoding-decoding-tokens-with-rs256-rsa)
- [The OAuth 2.0 Authorization Framework](https://datatracker.ietf.org/doc/html/rfc6749)
- [JSON Web Token (JWT)](https://datatracker.ietf.org/doc/html/rfc7519) - `sub`, `iat`, `exp`