from pwdlib import PasswordHash


async def hash_password(password: str) -> str:
    password_hash = PasswordHash.recommended()
    return password_hash.hash(password=password)


async def verify_password(password: str, hashed_password: str) -> bool:
    password_hash = PasswordHash.recommended()
    return password_hash.verify(
        password=password,
        hash=hashed_password,
    )
