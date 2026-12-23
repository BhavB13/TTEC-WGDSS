"""The certificate that encrypts traffic to other computers."""

from __future__ import annotations

import ipaddress
import logging
import os
import socket
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

from app.core.config import settings
from app.core.files import write_whole

logger = logging.getLogger(__name__)
VALID = timedelta(days=5 * 365)
RENEW_BEFORE = timedelta(days=30)


@dataclass(frozen=True)
class Certificate:
    cert_path: Path
    key_path: Path
    fingerprint: str
    expires: datetime
    own: bool  # made by WGDSS, so browsers warn until it is trusted


def host_names() -> list[str]:
    names = [socket.gethostname().lower(), socket.getfqdn().lower()]
    return [name for name in dict.fromkeys(names) if name and name != "localhost"]


def current(folder: Path) -> Certificate:
    """T&TEC's certificate when one is set, otherwise WGDSS's own."""

    if settings.TLS_CERT_PATH and settings.TLS_KEY_PATH:
        return _describe(Path(settings.TLS_CERT_PATH), Path(settings.TLS_KEY_PATH), own=False)
    cert, key = folder / "wgdss.crt", folder / "wgdss.key"
    if not _usable(cert, key):
        _make(cert, key)
        logger.info("Made a new certificate")
    return _describe(cert, key, own=True)


def _describe(cert_path: Path, key_path: Path, own: bool) -> Certificate:
    cert = x509.load_pem_x509_certificate(cert_path.read_bytes())
    text = cert.fingerprint(hashes.SHA256()).hex().upper()
    pairs = ":".join(text[i : i + 2] for i in range(0, len(text), 2))
    return Certificate(cert_path, key_path, pairs, cert.not_valid_after_utc, own)


def _usable(cert_path: Path, key_path: Path) -> bool:
    try:
        cert = x509.load_pem_x509_certificate(cert_path.read_bytes())
        key = serialization.load_pem_private_key(key_path.read_bytes(), None)
        names = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    except (OSError, ValueError, x509.ExtensionNotFound):
        return False
    known = {name.lower() for name in names.get_values_for_type(x509.DNSName)}
    return (
        key.public_key() == cert.public_key()
        and cert.not_valid_after_utc - datetime.now(timezone.utc) > RENEW_BEFORE
        and set(host_names()) <= known
    )


def _addresses() -> list[ipaddress.IPv4Address]:
    try:
        found = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
    except OSError:
        return []
    return [ipaddress.ip_address(text) for text in sorted({item[4][0] for item in found})]


def _make(cert_path: Path, key_path: Path) -> None:
    key = ec.generate_private_key(ec.SECP256R1())
    now, names = datetime.now(timezone.utc), host_names() or ["wgdss"]
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, names[0][:64])])
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + VALID)
        .add_extension(
            x509.SubjectAlternativeName(
                [x509.DNSName(name) for name in names]
                + [x509.IPAddress(address) for address in _addresses()]
            ),
            critical=False,
        )
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .sign(key, hashes.SHA256())
    )
    write_whole(
        key_path,
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ),
    )
    if os.name != "nt":  # on Windows the data folder itself is closed to others
        key_path.chmod(0o600)
    write_whole(cert_path, cert.public_bytes(serialization.Encoding.PEM))
