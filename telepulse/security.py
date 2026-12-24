"""Credential storage backed by the operating system credential service via keyring."""
import keyring
from keyring.errors import KeyringError

SERVICE = "TELEPULSE"
ACCOUNT = "telegram_bot_token"

class CredentialStoreError(RuntimeError):
    pass

def get_token() -> str | None:
    try:
        return keyring.get_password(SERVICE, ACCOUNT)
    except (KeyringError, RuntimeError) as exc:
        raise CredentialStoreError("The system credential store is unavailable. Configure a supported secure keyring backend; TELEPULSE will not save the token in plain text.") from exc

def set_token(token: str) -> None:
    try:
        keyring.set_password(SERVICE, ACCOUNT, token)
    except (KeyringError, RuntimeError) as exc:
        raise CredentialStoreError("Could not save the token to the system credential store. TELEPULSE did not write it to a file.") from exc

def delete_token() -> None:
    try:
        keyring.delete_password(SERVICE, ACCOUNT)
    except keyring.errors.PasswordDeleteError:
        return
    except (KeyringError, RuntimeError) as exc:
        raise CredentialStoreError("Could not remove the token from the system credential store.") from exc
