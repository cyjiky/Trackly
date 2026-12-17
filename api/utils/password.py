import bcrypt

def hash_password(raw_pass: str) -> str:
    try:
        salt, bytes = bcrypt.gensalt(), raw_pass.encode()
        hashed_password = bcrypt.hashpw(bytes, salt)
        return hashed_password.decode()
    except Exception as e:
        raise ValueError(f"Bcrypt: password encoding failed") from e


def check_password(entered_pass: str, hashed_pass: str) -> bool:
    try:
        return bcrypt.checkpw(entered_pass.encode(), hashed_pass.encode())
    except Exception as e:
        raise ValueError("Bcrypt: passwords comparing failed") from e
