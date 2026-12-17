"""User accounts for the chatbot. Create one with: make user

Passwords are never stored: only a salted scrypt hash, in data/users.json (not committed).
"""

import hashlib
import hmac
import json
import secrets
from getpass import getpass

from creatorops.config import settings

MIN_LENGTH = 8


def load_users() -> dict:
    path = settings.users_path
    return json.loads(path.read_text()) if path.exists() else {}


def hash_password(password: str, salt: str) -> str:
    return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1).hex()


def add_user(username: str, password: str) -> None:
    """Create a user, or change the password of an existing one."""
    username = username.strip().lower()
    if not username:
        raise ValueError("The username is empty.")
    if len(password) < MIN_LENGTH:
        raise ValueError(f"The password needs at least {MIN_LENGTH} characters.")
    salt = secrets.token_hex(16)
    users = {**load_users(), username: {"salt": salt, "hash": hash_password(password, salt)}}
    settings.users_path.write_text(json.dumps(users, indent=2))
    settings.users_path.chmod(0o600)  # only the owner of the computer account can read it


def check_login(username: str, password: str) -> bool:
    # an unknown user gets an empty hash: same work and same answer as a wrong password
    user = load_users().get(username.strip().lower(), {"salt": "00" * 16, "hash": ""})
    return hmac.compare_digest(hash_password(password, user["salt"]), user["hash"])


if __name__ == "__main__":
    name = input("Username: ")
    password = getpass("Password (not shown while you type): ")
    if password != getpass("Same password again: "):
        raise SystemExit("The two passwords are different, nothing was saved.")
    try:
        add_user(name, password)
    except ValueError as error:
        raise SystemExit(str(error))
    print(f"User {name.strip().lower()} saved.")
