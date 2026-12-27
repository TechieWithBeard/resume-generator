"""
Encrypted Local Credential Vault & URL/SSRF Guardrails.
Stores portal credentials encrypted at rest using PBKDF2-HMAC-SHA256 key derivation,
stream cipher + HMAC-SHA256 authentication tag (Encrypt-then-MAC), and strict 0600 file permissions.
Raw passwords are NEVER returned by summary APIs or logged to telemetry.
"""

import base64
import hashlib
import hmac
import ipaddress
import json
import os
import secrets
import socket
import urllib.parse
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from backend.app.services.app_paths import get_app_data_dir

DATA_DIR = get_app_data_dir()
VAULT_PATH = DATA_DIR / "credential_vault.json"
SESSIONS_DIR = DATA_DIR / "browser_sessions"
KEY_PATH = Path.home() / ".resume_architect_vault.key"


def validate_public_https_url(url: str) -> Tuple[bool, str]:
    """
    SSRF & Scheme Guardrail: validates that a URL is HTTPS and targets a public host
    (blocks file://, http://, localhost, loopback, link-local, and private IP networks).
    """
    raw = (url or "").strip()
    if not raw:
        return False, "URL is empty."
    try:
        parsed = urllib.parse.urlparse(raw)
    except Exception:
        return False, "Malformed URL."

    if parsed.scheme.lower() != "https":
        return False, "Only HTTPS URLs are permitted by security guardrails."

    host = (parsed.hostname or "").strip().lower()
    if not host:
        return False, "URL is missing a valid hostname."

    blocked_hosts = {"localhost", "127.0.0.1", "0.0.0.0", "::1", "metadata.google.internal"}
    if host in blocked_hosts or host.endswith(".local") or host.endswith(".internal"):
        return False, f"Blocked non-public host '{host}' by SSRF guardrail."

    # Check direct IP literal
    try:
        ip_obj = ipaddress.ip_address(host)
        if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved or ip_obj.is_multicast:
            return False, f"Blocked private/internal IP '{host}' by SSRF guardrail."
        return True, raw
    except ValueError:
        pass

    # Optional DNS resolution check (ignore DNS failure cleanly when offline; reject if resolves to private IP)
    try:
        infos = socket.getaddrinfo(host, None)
        for info in infos:
            ip_str = info[4][0]
            ip_obj = ipaddress.ip_address(ip_str)
            if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved:
                return False, f"Host '{host}' resolved to restricted internal IP."
    except Exception:
        pass

    return True, raw


def mask_username(username: str) -> str:
    """Masks an email or username before returning it to UI/API responses."""
    u = (username or "").strip()
    if not u:
        return ""
    if "@" in u:
        local, domain = u.split("@", 1)
        head = local[:2] if len(local) >= 2 else local[:1]
        return f"{head}***@{domain}"
    if len(u) <= 3:
        return u[0] + "***"
    return u[:2] + "***" + u[-1:]


class CredentialVault:
    """Encrypted per-source credential store with strict file permissions and key separation."""

    @staticmethod
    def _get_or_create_master_key() -> bytes:
        env_key = os.getenv("RESUME_ARCHITECT_VAULT_KEY")
        if env_key:
            return hashlib.sha256(env_key.encode("utf-8")).digest()

        if KEY_PATH.is_file():
            try:
                raw = KEY_PATH.read_text(encoding="utf-8").strip()
                return bytes.fromhex(raw)
            except Exception:
                pass

        key = secrets.token_bytes(32)
        KEY_PATH.write_text(key.hex(), encoding="utf-8")
        try:
            os.chmod(KEY_PATH, 0o600)
        except Exception:
            pass
        return key

    @staticmethod
    def _derive_keys(master: bytes, salt: bytes) -> Tuple[bytes, bytes]:
        stretched = hashlib.pbkdf2_hmac("sha256", master, salt, 120_000, dklen=64)
        return stretched[:32], stretched[32:]

    @staticmethod
    def _keystream(enc_key: bytes, nonce: bytes, length: int) -> bytes:
        blocks: List[bytes] = []
        counter = 0
        while sum(len(b) for b in blocks) < length:
            blk = hashlib.sha256(enc_key + nonce + counter.to_bytes(4, "big")).digest()
            blocks.append(blk)
            counter += 1
        return b"".join(blocks)[:length]

    def _encrypt(self, plaintext: str) -> str:
        master = self._get_or_create_master_key()
        salt = secrets.token_bytes(16)
        nonce = secrets.token_bytes(16)
        enc_key, mac_key = self._derive_keys(master, salt)

        pt_bytes = plaintext.encode("utf-8")
        ks = self._keystream(enc_key, nonce, len(pt_bytes))
        ct = bytes(a ^ b for a, b in zip(pt_bytes, ks))
        tag = hmac.new(mac_key, salt + nonce + ct, hashlib.sha256).digest()
        blob = base64.urlsafe_b64encode(salt + nonce + tag + ct).decode("ascii")
        return f"v1:{blob}"

    def _decrypt(self, token: str) -> Optional[str]:
        if not token or not token.startswith("v1:"):
            return None
        try:
            raw = base64.urlsafe_b64decode(token[3:].encode("ascii"))
            if len(raw) < 64:
                return None
            salt, nonce, tag, ct = raw[:16], raw[16:32], raw[32:64], raw[64:]
            master = self._get_or_create_master_key()
            enc_key, mac_key = self._derive_keys(master, salt)
            expected_tag = hmac.new(mac_key, salt + nonce + ct, hashlib.sha256).digest()
            if not hmac.compare_digest(tag, expected_tag):
                return None
            ks = self._keystream(enc_key, nonce, len(ct))
            pt = bytes(a ^ b for a, b in zip(ct, ks))
            return pt.decode("utf-8")
        except Exception:
            return None

    @staticmethod
    def _load_vault() -> Dict[str, Dict[str, Any]]:
        if not VAULT_PATH.is_file():
            return {}
        try:
            data = json.loads(VAULT_PATH.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    @staticmethod
    def _save_vault(vault: Dict[str, Dict[str, Any]]) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        VAULT_PATH.write_text(json.dumps(vault, indent=2), encoding="utf-8")
        try:
            os.chmod(VAULT_PATH, 0o600)
        except Exception:
            pass

    @staticmethod
    def _normalize_source_id(source_id: str) -> str:
        return "".join(c for c in (source_id or "").strip().lower() if c.isalnum() or c in ("_", "-"))

    def save_credentials(
        self,
        source_id: str,
        username: str,
        password: str,
        consent_to_save: bool = True,
    ) -> Dict[str, Any]:
        """Encrypts and stores credentials for a job source when explicit consent is granted."""
        sid = self._normalize_source_id(source_id)
        if not sid:
            raise ValueError("Valid source_id is required.")
        if not consent_to_save:
            raise ValueError("Explicit user consent is required before persisting credentials.")
        clean_user = (username or "").strip()
        if not clean_user or not password:
            raise ValueError("Both username and password are required.")

        vault = self._load_vault()
        vault[sid] = {
            "source_id": sid,
            "username_enc": self._encrypt(clean_user),
            "password_enc": self._encrypt(password),
            "username_masked": mask_username(clean_user),
            "updated_at": datetime.now().isoformat(timespec="seconds"),
        }
        self._save_vault(vault)
        return self.get_credential_status(sid)

    def get_credentials(self, source_id: str) -> Optional[Tuple[str, str]]:
        """Decrypts (username, password) for internal automation execution only."""
        sid = self._normalize_source_id(source_id)
        vault = self._load_vault()
        rec = vault.get(sid)
        if not rec:
            return None
        user = self._decrypt(rec.get("username_enc", ""))
        pw = self._decrypt(rec.get("password_enc", ""))
        if user and pw:
            return user, pw
        return None

    def get_credential_status(self, source_id: str) -> Dict[str, Any]:
        """Returns safe, masked credential metadata without exposing secrets."""
        sid = self._normalize_source_id(source_id)
        vault = self._load_vault()
        rec = vault.get(sid)
        if not rec:
            return {"source_id": sid, "has_saved_credentials": False, "username_masked": "", "updated_at": None}
        return {
            "source_id": sid,
            "has_saved_credentials": True,
            "username_masked": rec.get("username_masked", "***"),
            "updated_at": rec.get("updated_at"),
        }

    def list_statuses(self) -> Dict[str, Dict[str, Any]]:
        vault = self._load_vault()
        return {sid: self.get_credential_status(sid) for sid in vault.keys()}

    def delete_credentials(self, source_id: str) -> bool:
        sid = self._normalize_source_id(source_id)
        vault = self._load_vault()
        removed = sid in vault
        if removed:
            del vault[sid]
            self._save_vault(vault)
        session_file = SESSIONS_DIR / f"{sid}.json"
        if session_file.is_file():
            try:
                session_file.unlink()
            except Exception:
                pass
        return removed

    @staticmethod
    def get_session_state_path(source_id: str) -> Path:
        SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(SESSIONS_DIR, 0o700)
        except Exception:
            pass
        sid = CredentialVault._normalize_source_id(source_id) or "default"
        return SESSIONS_DIR / f"{sid}.json"


credential_vault = CredentialVault()
