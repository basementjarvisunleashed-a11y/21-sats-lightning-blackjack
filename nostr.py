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
import ipaddress
import struct
import time
from urllib.parse import urlparse

def _tls_context():
    # Explicit TLS 1.2 floor for relay wss sockets (CodeQL #5/#6).
    ctx = ssl.create_default_context()
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    return ctx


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


def _require_secure_relay(parsed):
    host=(parsed.hostname or "").lower()
    local=host in ("localhost","host.docker.internal") or host.endswith((".local",".internal"))
    if not local:
        try:
            ip=ipaddress.ip_address(host); local=ip.is_loopback or ip.is_private or ip.is_link_local
        except ValueError: pass
    if parsed.scheme=="wss" and host: return
    if parsed.scheme=="ws" and local: return
    raise ValueError("relay must use wss:// (ws only for local relays)")

def publish_to_relay(relay_url, event, timeout=10):
    """Publish one event; return the relay's OK response text."""
    parsed = urlparse(relay_url)
    _require_secure_relay(parsed)
    host = parsed.hostname
    port = parsed.port or (443 if parsed.scheme == "wss" else 80)
    path = parsed.path or "/"
    raw = socket.create_connection((host, port), timeout=timeout)
    sock = raw
    if parsed.scheme == "wss":
        sock = _tls_context().wrap_socket(raw, server_hostname=host)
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

# --- v12: NIP-44 v2, bech32 entities, relay query/pool, signers, builders --
import hmac as _hmac
import math as _math
from urllib.parse import parse_qs as _parse_qs, quote as _quote

def _hkdf_extract(ikm, salt):
    return _hmac.new(salt, ikm, hashlib.sha256).digest()

def _hkdf_expand(prk, info, length):
    out, block, i = b"", b"", 1
    while len(out) < length:
        block = _hmac.new(prk, block + info + bytes([i]), hashlib.sha256).digest()
        out += block; i += 1
    return out[:length]

def _chacha20(key, nonce12, data, counter=0):
    consts = b"expand 32-byte k"
    def rot(v, n): return ((v << n) | (v >> (32 - n))) & 0xFFFFFFFF
    def qr(s, a, b, c, d):
        s[a] = (s[a] + s[b]) & 0xFFFFFFFF; s[d] = rot(s[d] ^ s[a], 16)
        s[c] = (s[c] + s[d]) & 0xFFFFFFFF; s[b] = rot(s[b] ^ s[c], 12)
        s[a] = (s[a] + s[b]) & 0xFFFFFFFF; s[d] = rot(s[d] ^ s[a], 8)
        s[c] = (s[c] + s[d]) & 0xFFFFFFFF; s[b] = rot(s[b] ^ s[c], 7)
    out = bytearray()
    words = lambda b: list(struct.unpack("<%dI" % (len(b)//4), b))
    for off in range(0, len(data), 64):
        state = words(consts) + words(key) + [counter] + words(nonce12)
        work = state[:]
        for _ in range(10):
            qr(work,0,4,8,12); qr(work,1,5,9,13); qr(work,2,6,10,14); qr(work,3,7,11,15)
            qr(work,0,5,10,15); qr(work,1,6,11,12); qr(work,2,7,8,13); qr(work,3,4,9,14)
        block = struct.pack("<16I", *[((work[i]+state[i]) & 0xFFFFFFFF) for i in range(16)])
        chunk = data[off:off+64]
        out += bytes(x ^ y for x, y in zip(chunk, block))
        counter += 1
    return bytes(out)

def ecdh_shared_x(secret_hex, pubkey_hex):
    point = _lift_x(int(pubkey_hex, 16))
    if point is None: raise ValueError("invalid pubkey")
    shared = _mul(point, int(secret_hex, 16))
    if shared is None: raise ValueError("invalid shared secret")
    return shared[0].to_bytes(32, "big")

def nip44_conversation_key(secret_hex, pubkey_hex):
    return _hkdf_extract(ecdh_shared_x(secret_hex, pubkey_hex), b"nip44-v2")

def nip44_calc_padded_len(n):
    if n < 1: raise ValueError("plaintext too short")
    if n <= 32: return 32
    next_power = 1 << (_math.floor(_math.log2(n - 1)) + 1)
    chunk = 32 if next_power <= 256 else next_power // 8
    return chunk * (_math.floor((n - 1) / chunk) + 1)

def nip44_encrypt(plaintext, conversation_key, nonce=None):
    raw = plaintext.encode() if isinstance(plaintext, str) else plaintext
    if not 1 <= len(raw) <= 65535: raise ValueError("NIP-44 plaintext 1..65535 bytes")
    nonce = nonce or os.urandom(32)
    keys = _hkdf_expand(conversation_key, nonce, 76)
    padded = struct.pack(">H", len(raw)) + raw + b"\x00" * (nip44_calc_padded_len(len(raw)) - len(raw))
    cipher = _chacha20(keys[:32], keys[32:44], padded)
    mac = _hmac.new(keys[44:76], nonce + cipher, hashlib.sha256).digest()
    return base64.b64encode(b"\x02" + nonce + cipher + mac).decode()

def nip44_decrypt(payload_b64, conversation_key):
    try: raw = base64.b64decode(payload_b64, validate=True)
    except Exception: raise ValueError("invalid NIP-44 payload")
    if len(raw) < 99 or raw[0] != 2: raise ValueError("unsupported NIP-44 version")
    nonce, cipher, mac = raw[1:33], raw[33:-32], raw[-32:]
    keys = _hkdf_expand(conversation_key, nonce, 76)
    expect = _hmac.new(keys[44:76], nonce + cipher, hashlib.sha256).digest()
    if not _hmac.compare_digest(mac, expect): raise ValueError("NIP-44 MAC mismatch")
    padded = _chacha20(keys[:32], keys[32:44], cipher)
    n = struct.unpack(">H", padded[:2])[0]
    if n < 1 or 2 + nip44_calc_padded_len(n) != len(padded): raise ValueError("invalid NIP-44 padding")
    return padded[2:2+n].decode()

def nip44_encrypt_to(secret_hex, pubkey_hex, plaintext):
    return nip44_encrypt(plaintext, nip44_conversation_key(secret_hex, pubkey_hex))

def nip44_decrypt_from(secret_hex, pubkey_hex, payload):
    return nip44_decrypt(payload, nip44_conversation_key(secret_hex, pubkey_hex))

# bech32 generic + NIP-19 TLV entities
def bech32_encode(hrp, raw):
    data = _convertbits(raw, 8, 5)
    values = [ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp] + data
    polymod = _bech32_polymod(values + [0]*6) ^ 1
    checksum = [(polymod >> 5*(5-i)) & 31 for i in range(6)]
    return hrp + "1" + "".join(_BECH32[d] for d in data + checksum)

def bech32_decode(s):
    s = s.strip().lower()
    if "1" not in s: raise ValueError("invalid bech32")
    hrp, data_part = s.rsplit("1", 1)
    data = [_BECH32.index(c) for c in data_part]
    values = [ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp] + data
    if _bech32_polymod(values) != 1: raise ValueError("bech32 checksum mismatch")
    raw = _convertbits(data[:-6], 5, 8)
    # strip padding bits byte if present
    return hrp, bytes(raw)

def npub_decode(s):
    hrp, raw = bech32_decode(s)
    if hrp != "npub" or len(raw) < 32: raise ValueError("not an npub")
    pub = raw[:32].hex()
    if npub_encode(pub) != s.strip().lower(): raise ValueError("npub roundtrip mismatch")
    return pub

def _tlv_encode(items):
    out = b""
    for t, v in items:
        if isinstance(v, str): v = v.encode()
        out += bytes([t, len(v)]) + v
    return out

def _tlv_decode(raw):
    items, i = [], 0
    while i + 2 <= len(raw):
        t, ln = raw[i], raw[i+1]; i += 2
        items.append((t, raw[i:i+ln])); i += ln
    return items

def nprofile_encode(pubkey_hex, relays=None):
    items = [(0, bytes.fromhex(pubkey_hex))] + [(1, r) for r in (relays or [])]
    return bech32_encode("nprofile", _tlv_encode(items))

def nevent_encode(event_id_hex, relays=None, author=None, kind=None):
    items = [(0, bytes.fromhex(event_id_hex))] + [(1, r) for r in (relays or [])]
    if author: items.append((2, bytes.fromhex(author)))
    if kind is not None: items.append((3, struct.pack(">I", kind)))
    return bech32_encode("nevent", _tlv_encode(items))

def naddr_encode(kind, pubkey_hex, identifier, relays=None):
    items = [(0, identifier)] + [(1, r) for r in (relays or [])] + \
            [(2, bytes.fromhex(pubkey_hex)), (3, struct.pack(">I", kind))]
    return bech32_encode("naddr", _tlv_encode(items))

def entity_decode(s):
    hrp, raw = bech32_decode(s)
    if hrp == "npub": return {"type": "npub", "pubkey": npub_decode(s)}
    items = _tlv_decode(raw)
    out = {"type": hrp, "relays": [v.decode(errors="replace") for t, v in items if t == 1]}
    for t, v in items:
        if t == 0 and hrp in ("nprofile",): out["pubkey"] = v.hex()
        elif t == 0 and hrp == "nevent": out["id"] = v.hex()
        elif t == 0 and hrp == "naddr": out["identifier"] = v.decode(errors="replace")
        elif t == 2: out["author"] = v.hex()
        elif t == 3 and len(v) == 4: out["kind"] = struct.unpack(">I", v)[0]
    return out

# relay client: query/count/auth + pool health
def _ws_connect(relay_url, timeout=8):
    parsed = urlparse(relay_url)
    _require_secure_relay(parsed)
    host, port = parsed.hostname, parsed.port or (443 if parsed.scheme == "wss" else 80)
    path = parsed.path or "/"
    raw = socket.create_connection((host, port), timeout=timeout)
    sock = _tls_context().wrap_socket(raw, server_hostname=host) if parsed.scheme == "wss" else raw
    sock.settimeout(timeout)
    key = base64.b64encode(os.urandom(16)).decode()
    sock.sendall((f"GET {path} HTTP/1.1\r\nHost: {host}:{port}\r\nUpgrade: websocket\r\n"
                  f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
    resp = b""
    while b"\r\n\r\n" not in resp:
        chunk = sock.recv(4096)
        if not chunk: raise ConnectionError("relay handshake failed")
        resp += chunk
    if b"101" not in resp.split(b"\r\n", 1)[0]: raise ConnectionError("relay handshake refused")
    return sock

def query_relay(relay_url, filters, timeout=8, auth_secret=None, limit_messages=200):
    """REQ one filter dict (or list); return verified events until EOSE."""
    if isinstance(filters, dict): filters = [filters]
    sock = _ws_connect(relay_url, timeout)
    sub = "hgx" + os.urandom(4).hex()
    events = []
    try:
        _ws_send(sock, json.dumps(["REQ", sub] + filters))
        for _ in range(limit_messages):
            try: msg = json.loads(_ws_recv(sock))
            except Exception: break
            if not msg: continue
            if msg[0] == "AUTH" and auth_secret and len(msg) > 1:
                ev = sign_event(auth_secret, 22242, "", [["relay", relay_url], ["challenge", msg[1]]])
                _ws_send(sock, json.dumps(["AUTH", ev])); continue
            if msg[0] == "EVENT" and len(msg) > 2 and verify_event(msg[2]):
                events.append(msg[2])
            elif msg[0] in ("EOSE", "CLOSED"):
                break
        try: _ws_send(sock, json.dumps(["CLOSE", sub]))
        except Exception: pass
    finally:
        try: sock.close()
        except Exception: pass
    return events

def count_relay(relay_url, filter_, timeout=8):
    sock = _ws_connect(relay_url, timeout)
    sub = "hgx" + os.urandom(4).hex()
    try:
        _ws_send(sock, json.dumps(["COUNT", sub, filter_]))
        for _ in range(20):
            msg = json.loads(_ws_recv(sock))
            if msg and msg[0] == "COUNT" and len(msg) > 2:
                return int(msg[2].get("count", 0))
            if msg and msg[0] in ("CLOSED", "NOTICE"):
                raise ConnectionError(str(msg)[:160])
        raise ConnectionError("no COUNT response")
    finally:
        try: sock.close()
        except Exception: pass

class RelayPool:
    """Publish/query across relays with per-relay health; own relay first."""
    def __init__(self, relays):
        self.relays = list(relays or [])
        self.health = {r: {"ok": 0, "fail": 0, "last": None, "latency_ms": None} for r in self.relays}
    def publish(self, event, timeout=8):
        results = {}
        for relay in self.relays:
            t0 = time.time()
            try:
                res = publish_to_relay(relay, event, timeout=timeout)
                ok = '"OK"' in res and "true" in res
                results[relay] = {"ok": ok, "response": res[:160]}
                self.health[relay]["ok" if ok else "fail"] += 1
            except Exception as e:
                results[relay] = {"ok": False, "error": str(e)[:160]}
                self.health[relay]["fail"] += 1
            self.health[relay]["last"] = int(time.time())
            self.health[relay]["latency_ms"] = int((time.time()-t0)*1000)
        return results
    def query(self, filters, timeout=8):
        seen, out = set(), []
        for relay in self.relays:
            try:
                for ev in query_relay(relay, filters, timeout=timeout):
                    if ev["id"] not in seen:
                        seen.add(ev["id"]); out.append(ev)
                self.health[relay]["ok"] += 1
            except Exception:
                self.health[relay]["fail"] += 1
            self.health[relay]["last"] = int(time.time())
        return sorted(out, key=lambda e: e["created_at"], reverse=True)

# signer abstraction
class LocalSigner:
    type = "local"
    def __init__(self, secret_hex): self._secret = secret_hex
    def get_pubkey(self): return pubkey_from_secret(self._secret)
    def sign_event(self, kind, content, tags=None): return sign_event(self._secret, kind, content, tags)
    def nip44_encrypt(self, pubkey, plaintext): return nip44_encrypt_to(self._secret, pubkey, plaintext)
    def nip44_decrypt(self, pubkey, payload): return nip44_decrypt_from(self._secret, pubkey, payload)

class ReadOnlySigner:
    type = "readonly"
    def __init__(self, pubkey_hex): self._pub = pubkey_hex
    def get_pubkey(self): return self._pub
    def sign_event(self, *a, **k): raise PermissionError("read-only npub cannot sign")
    def nip44_encrypt(self, *a, **k): raise PermissionError("read-only npub cannot encrypt")
    def nip44_decrypt(self, *a, **k): raise PermissionError("read-only npub cannot decrypt")

def parse_bunker_uri(uri):
    uri = (uri or "").strip()
    if uri.startswith("bunker://"):
        parsed = urlparse(uri)
        pub = parsed.hostname or ""
        q = _parse_qs(parsed.query)
        return {"type": "bunker", "remote_pubkey": pub,
                "relays": q.get("relay", []), "secret": (q.get("secret") or [""])[0]}
    if uri.startswith("nostrconnect://"):
        parsed = urlparse(uri)
        q = _parse_qs(parsed.query)
        return {"type": "nostrconnect", "client_pubkey": parsed.hostname or "",
                "relays": q.get("relay", []), "secret": (q.get("secret") or [""])[0],
                "perms": (q.get("perms") or [""])[0], "name": (q.get("name") or [""])[0]}
    raise ValueError("expected bunker:// or nostrconnect:// URI")

def nip46_request(client_secret, remote_pubkey, method, params):
    rpc = {"id": os.urandom(8).hex(), "method": method, "params": params}
    content = nip44_encrypt_to(client_secret, remote_pubkey, json.dumps(rpc))
    return sign_event(client_secret, 24133, content, [["p", remote_pubkey]]), rpc["id"]

def nip46_decrypt_response(client_secret, event):
    return json.loads(nip44_decrypt_from(client_secret, event["pubkey"], event["content"]))

def nip55_intent_uri(kind, content, tags=None, callback=None):
    """Android signer (Amber-style) intent URI for signing an event."""
    unsigned = {"kind": kind, "content": content, "tags": tags or [],
                "created_at": int(time.time())}
    uri = "nostrsigner:" + _quote(json.dumps(unsigned), safe="")
    q = "type=sign_event"
    if callback: q += "&callbackUrl=" + _quote(callback, safe="")
    return uri + "?" + q

def verify_nip98(auth_header, url, method, body=b"", now=None, window=60):
    if not auth_header or not auth_header.startswith("Nostr "): return None
    try:
        event = json.loads(base64.b64decode(auth_header[6:]).decode())
    except Exception: return None
    if event.get("kind") != 27235 or not verify_event(event): return None
    if abs(int(now or time.time()) - int(event.get("created_at", 0))) > window: return None
    tags = {t[0]: t[1] for t in event.get("tags", []) if len(t) > 1}
    if tags.get("u") != url or tags.get("method", "").upper() != method.upper(): return None
    if body and tags.get("payload") != hashlib.sha256(body).hexdigest(): return None
    return event["pubkey"]

# event builders (schema: ["hgx","arcade/1"] tag on HGX events)
HGX_TAG = ["hgx", "arcade/1"]
def _with_hgx(tags): return list(tags or []) + [HGX_TAG]

def badge_definition_event(secret, badge_id, name, description, image=""):
    return sign_event(secret, 30009, "", _with_hgx(
        [["d", badge_id], ["name", name], ["description", description],
         ["image", image], ["thumb", image]]))

def badge_award_event(secret, badge_id, recipient_pubkey):
    dealer = pubkey_from_secret(secret)
    return sign_event(secret, 8, "", _with_hgx(
        [["a", f"30009:{dealer}:{badge_id}"], ["p", recipient_pubkey]]))

def standings_event(secret, game, window, rows):
    content = json.dumps({"schema": 1, "game": game, "window": window, "rows": rows})
    return sign_event(secret, 30078, content, _with_hgx(
        [["d", f"hgx-arcade:standings:{game}:{window}"]]))

def proof_event(secret, round_name, proof):
    content = json.dumps({"schema": 1, "round": round_name, "proof": proof})
    return sign_event(secret, 30078, content, _with_hgx(
        [["d", f"hgx-arcade:proof:{round_name}"]]))

def presence_event(secret, status, table_url="", expires=3600):
    tags = [["d", "general"], ["expiration", str(int(time.time()) + expires)]]
    if table_url: tags.append(["r", table_url])
    return sign_event(secret, 30315, status, _with_hgx(tags))

def live_table_event(secret, table_id, title, join_url, status="live"):
    return sign_event(secret, 30311, "", _with_hgx(
        [["d", f"hgx-arcade:table:{table_id}"], ["title", title],
         ["status", status], ["streaming", join_url],
         ["starts", str(int(time.time()))]]))

def live_chat_event(secret, live_coord, text, name=""):
    tags = [["a", live_coord, "", "root"]]
    if name: tags.append(["name", name])
    return sign_event(secret, 1311, text[:500], _with_hgx(tags))

def giftwrap_dm(secret, recipient_pubkey, text, subject="HGX Arcade invite"):
    """NIP-17/59: kind-14 rumor -> kind-13 seal -> kind-1059 wrap."""
    sender = pubkey_from_secret(secret)
    rumor = {"pubkey": sender, "created_at": int(time.time()), "kind": 14,
             "tags": [["p", recipient_pubkey], ["subject", subject]], "content": text}
    rumor["id"] = event_id(rumor)
    seal_content = nip44_encrypt_to(secret, recipient_pubkey, json.dumps(rumor))
    seal = sign_event(secret, 13, seal_content, [])
    wrap_secret = os.urandom(32).hex()
    while not 1 <= int(wrap_secret, 16) < N: wrap_secret = os.urandom(32).hex()
    wrap_content = nip44_encrypt_to(wrap_secret, recipient_pubkey, json.dumps(seal))
    # randomize wrap timestamp within +/-2 days per NIP-59
    ts = int(time.time()) - int.from_bytes(os.urandom(2), "big") % 172800
    return sign_event(wrap_secret, 1059, wrap_content,
                      [["p", recipient_pubkey]], created_at=ts)

def unwrap_dm(secret, wrap_event):
    seal = json.loads(nip44_decrypt_from(secret, wrap_event["pubkey"], wrap_event["content"]))
    if seal.get("kind") != 13 or not verify_event(seal): raise ValueError("bad seal")
    rumor = json.loads(nip44_decrypt_from(secret, seal["pubkey"], seal["content"]))
    if rumor.get("kind") != 14 or rumor.get("pubkey") != seal["pubkey"]:
        raise ValueError("bad rumor")
    return rumor

def zap_request_event(secret, recipient_pubkey, amount_msat, relays, event_id_ref=None, comment=""):
    tags = [["relays"] + list(relays), ["amount", str(int(amount_msat))],
            ["p", recipient_pubkey]]
    if event_id_ref: tags.append(["e", event_id_ref])
    return sign_event(secret, 9734, comment, _with_hgx(tags))

def nutzap_event(secret, recipient_pubkey, proofs, mint_url, comment=""):
    tags = [["p", recipient_pubkey], ["u", mint_url]]
    for proof in proofs: tags.append(["proof", json.dumps(proof)])
    return sign_event(secret, 9321, comment, _with_hgx(tags))

def mint_recommendation_event(secret, mint_url, pubkey_p2pk=""):
    tags = [["mint", mint_url]]
    if pubkey_p2pk: tags.append(["pubkey", pubkey_p2pk])
    return sign_event(secret, 10019, "", _with_hgx(tags))

def registry_table_event(secret, table_id, payload, expires=300):
    return sign_event(secret, 30078, json.dumps({"schema": 1, **payload}), _with_hgx(
        [["d", f"hgx-arcade:table:{table_id}"],
         ["expiration", str(int(time.time()) + expires)]]))

def game_catalog_event(secret, game_id, payload):
    return sign_event(secret, 30078, json.dumps({"schema": 1, **payload}), _with_hgx(
        [["d", f"hgx-arcade:game:{game_id}"]]))

def handler_event(secret, join_url, name="HGX Arcade"):
    return sign_event(secret, 31990, json.dumps(
        {"name": name, "about": "Bitcoin node + Lightning games + Nostr",
         "website": join_url}), _with_hgx(
        [["d", "hgx-arcade"], ["k", "30311"], ["k", "30078"],
         ["web", join_url + "/blackjack/<bech32>", "nevent"],
         ["web", join_url + "/", "npub"]]))

def reaction_event(secret, target_id, target_pubkey, content="+"):
    return sign_event(secret, 7, content, _with_hgx(
        [["e", target_id], ["p", target_pubkey]]))

def comment_event(secret, target_id, target_pubkey, target_kind, text):
    return sign_event(secret, 1111, text[:1000], _with_hgx(
        [["E", target_id], ["K", str(target_kind)], ["P", target_pubkey],
         ["e", target_id], ["k", str(target_kind)], ["p", target_pubkey]]))

def repost_event(secret, target_event):
    return sign_event(secret, 6, json.dumps(target_event), _with_hgx(
        [["e", target_event["id"]], ["p", target_event["pubkey"]]]))

def prefs_event(secret, prefs):
    """NIP-78 app data, NIP-44 self-encrypted."""
    pub = pubkey_from_secret(secret)
    content = nip44_encrypt_to(secret, pub, json.dumps({"schema": 1, "prefs": prefs}))
    return sign_event(secret, 30078, content, _with_hgx([["d", "hgx-arcade:prefs"]]))

def parse_profile(event):
    try: data = json.loads(event.get("content") or "{}")
    except Exception: data = {}
    return {"pubkey": event.get("pubkey"), "npub": npub_encode(event["pubkey"]),
            "name": data.get("display_name") or data.get("name") or "",
            "about": data.get("about", ""), "picture": data.get("picture", ""),
            "nip05": data.get("nip05", ""), "lud16": data.get("lud16", ""),
            "lud06": data.get("lud06", ""), "website": data.get("website", ""),
            "banner": data.get("banner", ""), "created_at": event.get("created_at")}

def parse_relay_list(event):
    read, write = [], []
    for t in event.get("tags", []):
        if len(t) > 1 and t[0] == "r":
            marker = t[2] if len(t) > 2 else ""
            if marker != "write": read.append(t[1])
            if marker != "read": write.append(t[1])
    return {"read": read, "write": write}

def parse_follows(event):
    return [t[1] for t in event.get("tags", []) if len(t) > 1 and t[0] == "p"]
