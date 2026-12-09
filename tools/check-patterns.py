#!/usr/bin/env python3
"""Pre-commit check: refuse private and public addresses, MAC addresses, e-mail addresses, keys, tokens and real
home paths.

Usage: tools/check-patterns.py [path ...]   (default: the whole repository; exit code 1 on findings)
Allowed: loopback and unspecified addresses, documentation ranges (192.0.2.0/24, 198.51.100.0/24, 203.0.113.0/24,
2001:db8::/32), the internal 10.0.0.0/24 and 10.0.1.0/24 (Docker networks of the examples), network addresses ending in .0.0 (e.g. 100.64.0.0/10
in comments), browser versions in User-Agent strings (Chrome/131.0.0.0), the MAC 02:00:00:00:00:00.
"""
import ipaddress, os, re, sys

PATTERNS = [
    (r"\b192\.168\.\d{1,3}\.\d{1,3}\b", "private LAN address"),
    (r"\b172\.(1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}\b", "private address"),
    (r"\b10\.(?!0\.[01]\.)\d{1,3}\.\d{1,3}\.\d{1,3}\b", "private address"),
    (r"\b(?!02:00:00:00:00:00)([0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}\b", "MAC address"),
    (r"[A-Za-z0-9._%+-]+@(?!example\.)[A-Za-z0-9.-]+\.[a-z]{2,}", "e-mail address"),
    (r"\bhf_[A-Za-z0-9]{20,}", "Hugging Face token"),
    (r"\bsk-[A-Za-z0-9]{20,}", "API key"),
    (r"tskey-[a-z]+-[A-Za-z0-9]{6,}", "Tailscale key"),
    (r"\bgh[pousr]_[A-Za-z0-9]{20,}", "GitHub token"),
    (r"BEGIN [A-Z ]*PRIVATE KEY", "private key"),
    (r"ssh-(ed25519|rsa) AAAA", "SSH key"),
    (r"SHA256:[A-Za-z0-9+/]{30,}", "SSH fingerprint"),
    (r"(?<![\w-])/home/(?!user\b|documenti\b|ingresso\b)[a-z]+", "real home directory"),
    (r"/var/home/(?!user\b)[a-z]+|/Users/(?!user\b)[A-Za-z]+", "real home directory"),
    # a literal value assigned to a key, token, secret or password (variables, placeholders and code are fine)
    (r"(?i)(key|token|secret|passw(or)?d|chiave)\w*[\"']?\s*[:=]\s*[\"']?(?![$<({\[])[A-Za-z0-9+/_-]{20,}",
     "secret value"),
]
RX = [(re.compile(p), n) for p, n in PATTERNS]

IPV4 = re.compile(r"(?<![\w.-])(?<!Chrome/)(\d{1,3}(?:\.\d{1,3}){3})(?![\w.]*\d)")
IPV6 = re.compile(r"(?<![\w:])((?:[0-9A-Fa-f]{0,4}:){2,7}[0-9A-Fa-f]{0,4})(?![\w:])")
DOCS = [ipaddress.ip_network(n) for n in ("192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24", "2001:db8::/32")]
CGNAT = ipaddress.ip_network("100.64.0.0/10")   # Tailscale addresses


def addresses(line):
    """Public IPv4 (and tailnet 100.64.0.0/10) and any IPv6 that is not loopback, unspecified or documentation."""
    for m in IPV4.finditer(line):
        try:
            a = ipaddress.ip_address(m.group(1))
        except ValueError:
            continue
        if a.is_loopback or a.is_unspecified or a.is_private or any(a in n for n in DOCS) or m.group(1).endswith(".0.0"):
            continue
        if a.is_global or a in CGNAT:
            yield "public or tailnet address"
    for m in IPV6.finditer(line):
        if m.group(1).count(":") < 2 or len([g for g in m.group(1).split(":") if g]) < 2:   # not a[::2]
            continue
        try:
            a = ipaddress.ip_address(m.group(1))
        except ValueError:
            continue
        if not (a.is_loopback or a.is_unspecified or any(a in n for n in DOCS)):
            yield "IPv6 address"


root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
paths = sys.argv[1:] or [root]
found = 0
for base in paths:
    walk = [(os.path.dirname(base), [], [os.path.basename(base)])] if os.path.isfile(base) else os.walk(base)
    for d, dirs, files in walk:
        dirs[:] = [x for x in dirs if x != ".git"]
        for f in files:
            p = os.path.join(d, f)
            try:
                lines = open(p, encoding="utf-8").read().splitlines()
            except (UnicodeDecodeError, OSError):
                continue
            for i, line in enumerate(lines, 1):
                names = [n for rx, n in RX if rx.search(line)] + list(addresses(line))
                for name in names:
                    print(f"{os.path.relpath(p, root)}:{i}: {name}")
                    found += 1
print("check-patterns: clean" if not found else f"check-patterns: {found} finding(s)")
sys.exit(1 if found else 0)
