#!/usr/bin/env python3
"""Minimal Nostr support, stdlib only.

- BIP-340 Schnorr sign/verify (pure Python secp256k1)
- NIP-01 event id + signing
- NIP-19 npub bech32 encoding
- Relay publishing over a minimal WebSocket client (ws:// and wss://)

No third-party dependencies, so the table runs anywhere Python does.
"""
import base64
import hashlib
import json
import os
import socket
import ssl
import struct
import time
from urllib.parse import urlparse

# --- secp256k1 -------------------------------------------------------------
P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
G = (
    0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
    0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8,
)


def _add(p1, p2):
    if p1 is None:
        return p2
    if p2 is None:
        return p1
    x1, y1 = p1
    x2, y2 = p2
    if x1 == x2 and (y1 + y2) % P == 0:
        return None
    if p1 == p2:
        lam = (3 * x1 * x1) * pow(2 * y1, P - 2, P) % P
    else:
        lam = (y2 - y1) * pow(x2 - x1, P - 2, P) % P
    x3 = (lam * lam - x1 - x2) % P
    return x3, (lam * (x1 - x3) - y1) % P


def _mul(point, scalar):
    result = None
    addend = point
    while scalar:
        if scalar & 1:
            result = _add(result, addend)
        addend = _add(addend, addend)
        scalar >>= 1
    return result


def _lift_x(x):
    if x >= P:
        return None
    y_sq = (pow(x, 3, P) + 7) % P
    y = pow(y_sq, (P + 1) // 4, P)
    if pow(y, 2, P) != y_sq:
        return None
    return x, y if y % 2 == 0 else P - y


def _tagged_hash(tag, msg):
    tag_hash = hashlib.sha256(tag.encode()).digest()
    return hashlib.sha256(tag_hash + tag_hash + msg).digest()


def pubkey_from_secret(secret_hex):
    d = int(secret_hex, 16)
    if not 1 <= d < N:
        raise ValueError("invalid secret key")
    return _mul(G, d)[0].to_bytes(32, "big").hex()


def schnorr_sign(secret_hex, msg32, aux_rand=None):
    d0 = int(secret_hex, 16)
    if not 1 <= d0 < N:
        raise ValueError("invalid secret key")
    point = _mul(G, d0)
    d = d0 if point[1] % 2 == 0 else N - d0
    aux = aux_rand if aux_rand is not None else os.urandom(32)
    t = (d ^ int.from_bytes(_tagged_hash("BIP0340/aux", aux), "big")).to_bytes(32, "big")
    rand = _tagged_hash("BIP0340/nonce", t + point[0].to_bytes(32, "big") + msg32)
    k0 = int.from_bytes(rand, "big") % N
    if k0 == 0:
        raise ValueError("nonce generation failed")
    r_point = _mul(G, k0)
    k = k0 if r_point[1] % 2 == 0 else N - k0
    e = int.from_bytes(
        _tagged_hash("BIP0340/challenge",
                     r_point[0].to_bytes(32, "big") + point[0].to_bytes(32, "big") + msg32),
        "big",
    ) % N
    sig = r_point[0].to_bytes(32, "big") + ((k + e * d) % N).to_bytes(32, "big")
    if not schnorr_verify(point[0].to_bytes(32, "big").hex(), msg32, sig.hex()):
        raise ValueError("signature self-check failed")
    return sig.hex()


def schnorr_verify(pubkey_hex, msg32, sig_hex):
    try:
        px = int(pubkey_hex, 16)
        sig = bytes.fromhex(sig_hex)
        if len(sig) != 64:
            return False
        r = int.from_bytes(sig[:32], "big")
        s = int.from_bytes(sig[32:], "big")
        if r >= P or s >= N:
            return False
        point = _lift_x(px)
        if point is None:
            return False
        e = int.from_bytes(
            _tagged_hash("BIP0340/challenge", sig[:32] + px.to_bytes(32, "big") + msg32),
            "big",
        ) % N
        r_point = _add(_mul(G, s), _mul(point, N - e))
        return (
            r_point is not None
            and r_point[1] % 2 == 0
            and r_point[0] == r
        )
    except Exception:
        return False


# --- bech32 / npub (NIP-19) -------------------------------------------------
_BECH32 = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"


def _bech32_polymod(values):
    chk = 1
    for v in values:
        b = chk >> 25
        chk = ((chk & 0x1FFFFFF) << 5) ^ v
        for i, g in enumerate([0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3]):
            if (b >> i) & 1:
                chk ^= g
    return chk


def _convertbits(data, frombits, tobits):
    acc = bits = 0
    out = []
    maxv = (1 << tobits) - 1
    for value in data:
        acc = (acc << frombits) | value
        bits += frombits
        while bits >= tobits:
            bits -= tobits
            out.append((acc >> bits) & maxv)
    if bits:
        out.append((acc << (tobits - bits)) & maxv)
    return out


def npub_encode(pubkey_hex):
    hrp = "npub"
    data = _convertbits(bytes.fromhex(pubkey_hex), 8, 5)
    values = [ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp] + data
    polymod = _bech32_polymod(values + [0] * 6) ^ 1
    checksum = [(polymod >> 5 * (5 - i)) & 31 for i in range(6)]
    return hrp + "1" + "".join(_BECH32[d] for d in data + checksum)


# --- events (NIP-01) ---------------------------------------------------------
def event_id(event):
    serialized = json.dumps(
        [0, event["pubkey"], event["created_at"], event["kind"],
         event["tags"], event["content"]],
        separators=(",", ":"), ensure_ascii=False,
    )
    return hashlib.sha256(serialized.encode()).hexdigest()


def sign_event(secret_hex, kind, content, tags=None, created_at=None):
    event = {
        "pubkey": pubkey_from_secret(secret_hex),
        "created_at": int(created_at or time.time()),
        "kind": kind,
        "tags": tags or [],
        "content": content,
    }
    event["id"] = event_id(event)
    event["sig"] = schnorr_sign(secret_hex, bytes.fromhex(event["id"]))
    return event


def verify_event(event):
    try:
        return (
            event["id"] == event_id(event)
            and schnorr_verify(event["pubkey"], bytes.fromhex(event["id"]), event["sig"])
        )
    except Exception:
        return False


# --- relay publishing (minimal WebSocket client) -----------------------------
def _ws_send(sock, payload):
    data = payload.encode()
    mask = os.urandom(4)
    header = bytearray([0x81])
    if len(data) < 126:
        header.append(0x80 | len(data))
    elif len(data) < 65536:
        header.append(0x80 | 126)
        header += struct.pack(">H", len(data))
    else:
        header.append(0x80 | 127)
        header += struct.pack(">Q", len(data))
    header += mask
    masked = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
    sock.sendall(bytes(header) + masked)


def _ws_recv(sock):
    def read_exact(n):
        buf = b""
        while len(buf) < n:
            chunk = sock.recv(n - len(buf))
            if not chunk:
                raise ConnectionError("relay closed connection")
            buf += chunk
        return buf

    first, second = read_exact(2)
    length = second & 0x7F
    if length == 126:
        length = struct.unpack(">H", read_exact(2))[0]
    elif length == 127:
        length = struct.unpack(">Q", read_exact(8))[0]
    if second & 0x80:
        mask = read_exact(4)
        payload = bytes(b ^ mask[i % 4] for i, b in enumerate(read_exact(length)))
    else:
        payload = read_exact(length)
    return payload.decode(errors="replace")


def publish_to_relay(relay_url, event, timeout=10):
    """Publish one event; return the relay's OK response text."""
    parsed = urlparse(relay_url)
    host = parsed.hostname
    port = parsed.port or (443 if parsed.scheme == "wss" else 80)
    path = parsed.path or "/"
    raw = socket.create_connection((host, port), timeout=timeout)
    sock = raw
    if parsed.scheme == "wss":
        sock = ssl.create_default_context().wrap_socket(raw, server_hostname=host)
    sock.settimeout(timeout)
    try:
        key = base64.b64encode(os.urandom(16)).decode()
        sock.sendall((
            f"GET {path} HTTP/1.1\r\nHost: {host}:{port}\r\n"
            "Upgrade: websocket\r\nConnection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
        ).encode())
        response = b""
        while b"\r\n\r\n" not in response:
            chunk = sock.recv(4096)
            if not chunk:
                raise ConnectionError("relay handshake failed")
            response += chunk
        if b"101" not in response.split(b"\r\n", 1)[0]:
            raise ConnectionError(f"relay handshake refused: {response[:120]!r}")
        _ws_send(sock, json.dumps(["EVENT", event]))
        for _ in range(10):
            message = _ws_recv(sock)
            try:
                parsed_msg = json.loads(message)
            except Exception:
                continue
            if parsed_msg and parsed_msg[0] in ("OK", "NOTICE"):
                return message
        return "no OK received"
    finally:
        try:
            sock.close()
        except Exception:
            pass
