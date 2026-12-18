import bcrypt

def hash_password(
    raw_pass: str
) -> str:
    try:
        salt = bcrypt.gensalt()
        pwd_bytes = raw_pass.encode("utf-8")
        hashed_password = bcrypt.hashpw(pwd_bytes, salt)
        return hashed_password.decode("utf-8")
    except Exception as e:
        raise ValueError("Bcrypt: password encoding failed") from e


def validate_password(
    raw_pass: str,
    hashed_pass: str,
) -> bool:
    try:
        return bcrypt.checkpw(
            raw_pass.encode("utf-8"),
            hashed_pass.encode("utf-8"),
        )
    except Exception as e:
        raise ValueError("Bcrypt: passwords comparing failed") from e


__all__ = (
    "hash_password",
    "validate_password",
)
