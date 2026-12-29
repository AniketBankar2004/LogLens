import secrets
import hashlib


def generate_api_key():

    random_key = secrets.token_urlsafe(32)

    return f"ll_live_{random_key}"


def hash_api_key(api_key: str):

    return hashlib.sha256(
        api_key.encode("utf-8")
    ).hexdigest()