#!/usr/bin/env python3
"""Detect a project's stack and crypto-relevant versions for post-quantum research.

Read-only and offline. Reports components (runtimes, locked packages, base images,
TLS terminators, infrastructure files), pinned TLS/SSH settings, private-key files
(path and PEM label only, never contents), suggested local probes and research
targets. It is not a vulnerability scanner: the agent decides what to measure and
research next.

Usage: detect_stack.py PRIMARY [--related PATH ...] [--format json|markdown]
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

SKIP_DIRS = {
    '.git', '.hg', '.svn', 'node_modules', 'vendor', 'dist', 'build', 'tmp', 'coverage', 'log',
    '.venv', 'venv', '__pycache__', 'target', '.next', '.nuxt', '.bundle', 'Pods', 'DerivedData',
    '.terraform', '.gradle', '.idea', '.cache', 'bower_components', '.claude', '.codex', '.cursor',
    '.superpowers', '.scratch', '.worktrees',
}
MAX_FILE = 2 * 1024 * 1024
MAX_LOCKFILE = 20 * 1024 * 1024
MAX_FILES = 50000

# Crypto-relevant packages per ecosystem. Entries ending in '*' match by prefix.
CRYPTO_PACKAGES = {
    'ruby': [
        'openssl', 'rails', 'jwt', 'json-jwt', 'jose', 'rbnacl', 'lockbox', 'attr_encrypted', 'devise',
        'doorkeeper', 'omniauth*', 'ruby-saml', 'saml2', 'bcrypt', 'argon2', 'webauthn', 'rotp', 'net-ssh',
        'net-sftp', 'net-scp', 'ed25519', 'x25519', 'bcrypt_pbkdf', 'faraday', 'httparty', 'http', 'excon',
        'typhoeus', 'httpx', 'pg', 'mysql2', 'trilogy', 'redis', 'redis-client', 'mongo', 'mongoid',
        'aws-sdk-core', 'aws-sdk-kms', 'google-cloud-kms', 'stripe', 'sidekiq', 'puma', 'falcon', 'grpc',
        'openid_connect', 'oauth2', 'capistrano',
    ],
    'go': [
        'golang.org/x/crypto', 'github.com/golang-jwt/jwt*', 'github.com/lestrrat-go/jwx*',
        'github.com/go-jose/go-jose*', 'gopkg.in/square/go-jose*', 'github.com/cloudflare/circl',
        'github.com/open-quantum-safe/*', 'google.golang.org/grpc', 'github.com/jackc/pgx*', 'github.com/lib/pq',
        'go.mongodb.org/mongo-driver*', 'github.com/redis/go-redis*', 'github.com/caddyserver/caddy*',
        'github.com/caddyserver/certmagic', 'github.com/aws/aws-sdk-go-v2/service/kms', 'filippo.io/*',
        'github.com/go-webauthn/webauthn', 'github.com/crewjam/saml', 'github.com/pquerna/otp',
    ],
    'node': [
        'jsonwebtoken', 'jose', 'node-jose', 'node-forge', 'tweetnacl', 'libsodium-wrappers', 'sodium-native',
        '@noble/*', 'bcrypt', 'bcryptjs', 'argon2', 'crypto-js', 'openpgp', 'ssh2', 'pg', 'mysql2', 'mongodb',
        'mongoose', 'ioredis', 'redis', '@aws-sdk/client-kms', 'undici', 'axios', 'got', 'node-fetch',
        '@grpc/grpc-js', 'passport-saml', '@node-saml/*', '@simplewebauthn/*', 'otplib', 'elliptic',
        '@peculiar/*', 'next-auth', '@auth/*', 'express-session', 'cookie-signature',
    ],
    'python': [
        'cryptography', 'pyopenssl', 'pycryptodome', 'pycryptodomex', 'pyjwt', 'python-jose', 'jwcrypto',
        'authlib', 'paramiko', 'asyncssh', 'bcrypt', 'argon2-cffi', 'passlib', 'pynacl', 'requests', 'httpx',
        'urllib3', 'aiohttp', 'psycopg', 'psycopg2', 'psycopg2-binary', 'pymongo', 'redis', 'boto3', 'botocore',
        'grpcio', 'python3-saml', 'pysaml2', 'webauthn', 'pyotp', 'liboqs-python', 'django', 'itsdangerous',
    ],
    'rust': [
        'rustls', 'ring', 'aws-lc-rs', 'aws-lc-sys', 'openssl', 'openssl-sys', 'native-tls', 'ml-kem', 'ml-dsa',
        'slh-dsa', 'x25519-dalek', 'ed25519-dalek', 'p256', 'p384', 'rsa', 'jsonwebtoken', 'josekit', 'russh',
        'ssh2', 'tokio-rustls', 'hyper-rustls', 'reqwest', 'sqlx', 'tokio-postgres', 'mongodb', 'redis', 'oqs',
        'boring', 'rcgen',
    ],
    'php': [
        'firebase/php-jwt', 'lcobucci/jwt', 'web-token/*', 'phpseclib/phpseclib', 'paragonie/*',
        'defuse/php-encryption', 'guzzlehttp/guzzle', 'onelogin/php-saml', 'web-auth/webauthn-lib',
        'laravel/framework', 'symfony/http-client', 'aws/aws-sdk-php', 'mongodb/mongodb', 'predis/predis',
    ],
    'dotnet': [
        'System.IdentityModel.Tokens.Jwt', 'Microsoft.IdentityModel.*', 'BouncyCastle*', 'Portable.BouncyCastle',
        'NSec.Cryptography', 'libsodium', 'SSH.NET', 'Npgsql', 'MongoDB.Driver', 'StackExchange.Redis',
        'AWSSDK.KeyManagementService', 'Azure.Security.KeyVault.*', 'Fido2*', 'Sustainsys.Saml2',
        'BCrypt.Net-Next', 'Konscious.Security.Cryptography.Argon2',
    ],
    'java': [
        'org.bouncycastle:*', 'io.jsonwebtoken:*', 'com.nimbusds:nimbus-jose-jwt', 'com.auth0:java-jwt',
        'org.springframework.security:*', 'com.jcraft:jsch', 'com.github.mwiede:jsch', 'org.apache.sshd:*',
        'org.postgresql:postgresql', 'org.mongodb:*', 'io.lettuce:*', 'redis.clients:jedis',
        'software.amazon.awssdk:kms', 'com.google.crypto.tink:*', 'org.opensaml:*', 'com.yubico:*',
        'io.netty:netty-handler', 'io.netty:netty-tcnative*', 'org.conscrypt:*',
    ],
    'swift': [
        'swift-crypto', 'swift-nio-ssl', 'swift-certificates', 'jwt-kit', 'swift-jwt', 'cryptoswift',
        'grpc-swift', 'swift-sodium', 'vapor',
    ],
}


# Password hashing, OTP and similar: crypto-relevant for the inventory, but not a quantum problem.
NOT_QUANTUM_RELEVANT = {'bcrypt', 'bcryptjs', 'argon2', 'argon2-cffi', 'passlib', 'rotp', 'pyotp', 'otplib',
                        'bcrypt_pbkdf', 'BCrypt.Net-Next', 'Konscious.Security.Cryptography.Argon2',
                        'github.com/pquerna/otp'}


def is_crypto_package(ecosystem, name):
    for entry in CRYPTO_PACKAGES.get(ecosystem, []):
        if entry.endswith('*'):
            if name.lower().startswith(entry[:-1].lower()):
                return True
        elif name.lower() == entry.lower():
            return True
    return False


class Detector:
    def __init__(self):
        self.components = []
        self.tls_settings = []
        self.key_material = []
        self.skipped = {'too_large': 0, 'unreadable': 0, 'binary': 0, 'symlink': 0, 'file_limit': 0}
        self._seen = set()

    # -- recording -------------------------------------------------------
    def component(self, name, kind, ecosystem, version, evidence, flags=None):
        key = (name, kind, version, evidence)
        if key in self._seen:
            return
        self._seen.add(key)
        item = {'name': name, 'kind': kind, 'ecosystem': ecosystem, 'version': version, 'evidence': evidence}
        if flags:
            item['flags'] = flags
        self.components.append(item)

    def package(self, ecosystem, name, version, evidence):
        if is_crypto_package(ecosystem, name):
            flags = ['not-quantum-relevant'] if name in NOT_QUANTUM_RELEVANT else None
            self.component(name, 'package', ecosystem, version, evidence, flags)

    def runtime(self, name, version, evidence):
        self.component(name, 'runtime', name, version, evidence)

    # -- walking ---------------------------------------------------------
    def scan_root(self, label, root):
        root = Path(root).resolve()
        count = 0
        for dirpath, dirnames, filenames in os.walk(root):
            # Skip vendored/agent dirs and nested repositories or git worktrees (their own scan root).
            kept = []
            for d in sorted(dirnames):
                if (Path(dirpath) / d).is_symlink():
                    self.skipped['symlink'] += 1
                elif d not in SKIP_DIRS and not (Path(dirpath) / d / '.git').exists():
                    kept.append(d)
            dirnames[:] = kept
            for fname in sorted(filenames):
                path = Path(dirpath) / fname
                if path.is_symlink():
                    self.skipped['symlink'] += 1
                    continue
                count += 1
                if count > MAX_FILES:
                    self.skipped['file_limit'] += 1
                    continue
                rel = path.relative_to(root).as_posix()
                self.scan_file(label, path, rel)

    def read(self, path, limit=MAX_FILE):
        try:
            if path.stat().st_size > limit:
                self.skipped['too_large'] += 1
                return None
            data = path.read_bytes()
        except OSError:
            self.skipped['unreadable'] += 1
            return None
        if b'\0' in data[:8192]:
            self.skipped['binary'] += 1
            return None
        return data.decode('utf-8', errors='replace')

    def scan_file(self, label, path, rel):
        name = path.name
        ev = lambda line: f'{label}:{rel}:{line}'  # noqa: E731
        if is_key_file(name) or looks_like_key(path):
            self.scan_key_file(label, path, rel)
            return
        if name.startswith('.env'):
            text = self.read(path)
            if text is not None:
                self.scan_embedded_keys(text, ev)
            return
        handler = FILE_HANDLERS.get(name)
        if handler is None:
            for suffix, suffix_handler in SUFFIX_HANDLERS:
                if name.endswith(suffix):
                    handler = suffix_handler
                    break
        dockerfile = is_dockerfile(name)
        settings = wants_settings_scan(name) and handler not in LOCKFILE_HANDLERS
        infra = wants_infra_scan(name)
        if handler is None and not (dockerfile or settings or infra):
            return
        limit = MAX_LOCKFILE if handler in LOCKFILE_HANDLERS else MAX_FILE
        text = self.read(path, limit)
        if text is None:
            return
        if handler:
            handler(self, text, ev, path)
        if dockerfile:
            parse_dockerfile(self, text, ev)
        if infra:
            scan_infra(self, name, rel, text, ev)
        if settings:
            scan_tls_settings(self, name, text, ev)
        if settings or infra or dockerfile:
            self.scan_embedded_keys(text, ev)

    def scan_embedded_keys(self, text, ev):
        # Private keys pasted into config or env files: line and label only, never contents.
        if '-----BEGIN' not in text:
            return
        for m in re.finditer(r'-----BEGIN ([A-Z0-9 ]*PRIVATE KEY)-----', text):
            line = text.count('\n', 0, m.start()) + 1
            self.key_material.append({'evidence': ev(line), 'label': m.group(1)})

    def scan_key_file(self, label, path, rel):
        if path.suffix.lower() in ('.p12', '.pfx', '.jks', '.keystore'):
            self.key_material.append({'evidence': f'{label}:{rel}', 'label': 'binary keystore'})
            return
        try:
            with path.open('rb') as handle:
                head = handle.read(4096).decode('ascii', errors='replace')
        except OSError:
            self.skipped['unreadable'] += 1
            return
        labels = list(dict.fromkeys(re.findall(r'-----BEGIN ([A-Z0-9 ]+)-----', head)))
        if head.startswith('PuTTY-User-Key-File'):
            labels.append('PUTTY PRIVATE KEY')
        # Rails master.key, raw key bytes, DER: still a secret, so list it without opening further.
        for found in labels or ['no PEM header (treat as secret)']:
            self.key_material.append({'evidence': f'{label}:{rel}', 'label': found})


# -- parsers ---------------------------------------------------------------
def lines(text):
    return enumerate(text.splitlines(), 1)


def parse_gemfile_lock(d, text, ev, path):
    in_specs = False
    for n, line in lines(text):
        if line.strip() == 'specs:':
            in_specs = True
            continue
        if not line.startswith(' '):
            in_specs = False
        m = re.match(r'^ {4}([A-Za-z0-9_.\-]+) \(([^)]+)\)$', line)
        if in_specs and m:
            d.package('ruby', m.group(1), m.group(2).split('-')[0], ev(n))


def parse_gemfile(d, text, ev, path):
    for n, line in lines(text):
        m = re.match(r'''^\s*ruby\s+['"]([^'"]+)['"]''', line)
        if m:
            d.runtime('ruby', m.group(1), ev(n))


def parse_plain_version(runtime):
    def parse(d, text, ev, path):
        for n, line in lines(text):
            value = line.strip()
            if value and not value.startswith('#'):
                d.runtime(runtime, re.sub(r'^(ruby-|v|python-)', '', value), ev(n))
                return
    return parse


TOOL_VERSIONS = {'ruby': 'ruby', 'nodejs': 'node', 'node': 'node', 'golang': 'go', 'go': 'go',
                 'python': 'python', 'java': 'java', 'rust': 'rust', 'php': 'php', 'elixir': 'elixir',
                 'erlang': 'erlang', 'dotnet': 'dotnet', 'dotnet-core': 'dotnet'}


def parse_tool_versions(d, text, ev, path):
    for n, line in lines(text):
        parts = line.split()
        if len(parts) >= 2 and parts[0] in TOOL_VERSIONS:
            d.runtime(TOOL_VERSIONS[parts[0]], parts[1], ev(n))


def parse_go_mod(d, text, ev, path):
    in_require = False
    for n, line in lines(text):
        s = line.strip()
        m = re.match(r'^go\s+(\d+\.\d+(?:\.\d+)?)', s)
        if m:
            d.runtime('go', m.group(1), ev(n))
        m = re.match(r'^toolchain\s+go(\S+)', s)
        if m:
            d.component('go-toolchain', 'runtime', 'go', m.group(1), ev(n))
        if s.startswith('require ('):
            in_require = True
            continue
        if in_require and s == ')':
            in_require = False
            continue
        m = re.match(r'^(?:require\s+)?(\S+)\s+(v\S+)', s) if (in_require or s.startswith('require ')) else None
        if m:
            d.package('go', m.group(1), m.group(2), ev(n))


def line_of(text, needle):
    idx = text.find(needle)
    return text.count('\n', 0, idx) + 1 if idx >= 0 else 1


def parse_package_json(d, text, ev, path):
    try:
        data = json.loads(text)
    except ValueError:
        return
    engines = data.get('engines') or {}
    if isinstance(engines, dict) and engines.get('node'):
        d.runtime('node', str(engines['node']), ev(line_of(text, '"engines"')))
    has_lock = any((path.parent / f).exists() for f in ('package-lock.json', 'pnpm-lock.yaml', 'yarn.lock'))
    if has_lock:
        return
    for section in ('dependencies', 'devDependencies'):
        for name, rng in (data.get(section) or {}).items():
            d.package('node', name, str(rng), ev(line_of(text, f'"{name}"')))


def parse_package_lock(d, text, ev, path):
    try:
        data = json.loads(text)
    except ValueError:
        return
    for key, info in (data.get('packages') or {}).items():
        if not key or not isinstance(info, dict):
            continue
        name = key.split('node_modules/')[-1]
        d.package('node', name, info.get('version'), ev(line_of(text, f'"{key}"')))
    for name, info in (data.get('dependencies') or {}).items():
        if isinstance(info, dict):
            d.package('node', name, info.get('version'), ev(line_of(text, f'"{name}"')))


def parse_pnpm_lock(d, text, ev, path):
    for n, line in lines(text):
        m = re.match(r'''^ {2}['"]?/?((?:@[^@/\s'"]+/)?[^@/\s'"]+)@([^(:'"\s]+)''', line)
        if m:
            d.package('node', m.group(1), m.group(2), ev(n))


def parse_yarn_lock(d, text, ev, path):
    names = []
    for n, line in lines(text):
        if line and not line.startswith(' ') and line.rstrip().endswith(':'):
            names = []
            for spec in line.rstrip(':').split(','):
                spec = spec.strip().strip('"')
                m = re.match(r'^((?:@[^@/]+/)?[^@]+)@', spec)
                if m:
                    names.append(m.group(1))
            continue
        m = re.match(r'''^ {2}version:?\s+"?([^"\s]+)"?''', line)
        if m and names:
            for name in dict.fromkeys(names):
                d.package('node', name, m.group(1), ev(n))
            names = []


def parse_toml_packages(ecosystem):
    def parse(d, text, ev, path):
        name = None
        for n, line in lines(text):
            m = re.match(r'^name\s*=\s*"([^"]+)"', line)
            if m:
                name = m.group(1)
                continue
            m = re.match(r'^version\s*=\s*"([^"]+)"', line)
            if m and name:
                d.package(ecosystem, name, m.group(1), ev(n))
                name = None
            if line.startswith('[['):
                name = None
    return parse


def parse_requirements(d, text, ev, path):
    for n, line in lines(text):
        m = re.match(r'^\s*([A-Za-z0-9_.\-]+)(?:\[[^\]]*\])?\s*(==|>=|~=|<=)\s*([^\s;#,]+)', line)
        if m:
            d.package('python', m.group(1).lower(), m.group(3), ev(n))


def parse_pyproject(d, text, ev, path):
    for n, line in lines(text):
        m = re.match(r'''^\s*requires-python\s*=\s*['"]([^'"]+)['"]''', line)
        if m:
            d.runtime('python', m.group(1), ev(n))


def parse_composer_lock(d, text, ev, path):
    try:
        data = json.loads(text)
    except ValueError:
        return
    for section in ('packages', 'packages-dev'):
        for pkg in data.get(section) or []:
            name = pkg.get('name', '')
            d.package('php', name, pkg.get('version'), ev(line_of(text, f'"name": "{name}"')))


def parse_composer_json(d, text, ev, path):
    try:
        data = json.loads(text)
    except ValueError:
        return
    php = (data.get('require') or {}).get('php')
    if php:
        d.runtime('php', php, ev(line_of(text, '"php"')))


def parse_package_resolved(d, text, ev, path):
    try:
        data = json.loads(text)
    except ValueError:
        return
    pins = data.get('pins') or (data.get('object') or {}).get('pins') or []
    for pin in pins:
        name = (pin.get('identity') or pin.get('package') or '').lower()
        version = (pin.get('state') or {}).get('version')
        d.package('swift', name, version, ev(line_of(text, name)))


def parse_package_swift(d, text, ev, path):
    m = re.search(r'swift-tools-version:\s*([\d.]+)', text)
    if m:
        d.runtime('swift', m.group(1), ev(line_of(text, 'swift-tools-version')))


def parse_csproj(d, text, ev, path):
    for n, line in lines(text):
        m = re.search(r'<TargetFrameworks?>([^<]+)<', line)
        if m:
            for tfm in m.group(1).split(';'):
                d.runtime('dotnet', tfm.strip(), ev(n))
        m = re.search(r'<PackageReference\s+Include="([^"]+)"(?:\s+Version="([^"]+)")?', line)
        if m:
            d.package('dotnet', m.group(1), m.group(2), ev(n))


def parse_pom(d, text, ev, path):
    for m in re.finditer(r'<dependency>(.*?)</dependency>', text, re.S):
        block = m.group(1)
        g = re.search(r'<groupId>([^<]+)</groupId>', block)
        a = re.search(r'<artifactId>([^<]+)</artifactId>', block)
        v = re.search(r'<version>([^<]+)</version>', block)
        if g and a:
            line = text.count('\n', 0, m.start()) + 1
            d.package('java', f'{g.group(1)}:{a.group(1)}', v.group(1) if v else None, ev(line))
    for n, line in lines(text):
        m = re.search(r'<(maven\.compiler\.release|maven\.compiler\.target|java\.version|release)>(\d+)<', line)
        if m:
            d.runtime('java', m.group(2), ev(n))


def parse_gradle(d, text, ev, path):
    for n, line in lines(text):
        for m in re.finditer(r'''['"]([\w.\-]+):([\w.\-]+):([\w.\-]+)['"]''', line):
            d.package('java', f'{m.group(1)}:{m.group(2)}', m.group(3), ev(n))
        m = re.search(r'(?:JavaLanguageVersion\.of|jvmToolchain)\((\d+)\)|JavaVersion\.VERSION_(\d+)', line)
        if m:
            d.runtime('java', m.group(1) or m.group(2), ev(n))


FILE_HANDLERS = {
    'Gemfile.lock': parse_gemfile_lock,
    'Gemfile': parse_gemfile,
    '.ruby-version': parse_plain_version('ruby'),
    '.nvmrc': parse_plain_version('node'),
    '.node-version': parse_plain_version('node'),
    '.python-version': parse_plain_version('python'),
    '.tool-versions': parse_tool_versions,
    'go.mod': parse_go_mod,
    'package.json': parse_package_json,
    'package-lock.json': parse_package_lock,
    'npm-shrinkwrap.json': parse_package_lock,
    'pnpm-lock.yaml': parse_pnpm_lock,
    'yarn.lock': parse_yarn_lock,
    'poetry.lock': parse_toml_packages('python'),
    'uv.lock': parse_toml_packages('python'),
    'pyproject.toml': parse_pyproject,
    'Cargo.lock': parse_toml_packages('rust'),
    'composer.lock': parse_composer_lock,
    'composer.json': parse_composer_json,
    'Package.resolved': parse_package_resolved,
    'Package.swift': parse_package_swift,
    'pom.xml': parse_pom,
    'build.gradle': parse_gradle,
    'build.gradle.kts': parse_gradle,
}
SUFFIX_HANDLERS = [
    ('.csproj', parse_csproj),
    ('.fsproj', parse_csproj),
]
for _name in ('requirements.txt', 'requirements-dev.txt', 'requirements.in'):
    FILE_HANDLERS[_name] = parse_requirements
LOCKFILE_HANDLERS = {FILE_HANDLERS[n] for n in ('Gemfile.lock', 'package-lock.json', 'npm-shrinkwrap.json',
                                                 'pnpm-lock.yaml', 'yarn.lock', 'poetry.lock', 'uv.lock',
                                                 'Cargo.lock', 'composer.lock')}


# -- key files -------------------------------------------------------------
KEY_SUFFIXES = ('.key', '.pem', '.p8', '.ppk', '.p12', '.pfx', '.jks', '.keystore', '.crt', '.cer')
KEY_NAMES = {'id_rsa', 'id_dsa', 'id_ecdsa', 'id_ed25519', 'id_ecdsa_sk', 'id_ed25519_sk',
             'ssh_host_rsa_key', 'ssh_host_ecdsa_key', 'ssh_host_ed25519_key'}


def is_key_file(name):
    return name in KEY_NAMES or name.lower().endswith(KEY_SUFFIXES)


def looks_like_key(path):
    """Custom-named key files (e.g. deploy/github_deploy): peek at the first bytes of extensionless files."""
    if path.suffix or path.name.startswith('.'):
        return False
    try:
        if path.stat().st_size > 64 * 1024:
            return False
        with path.open('rb') as handle:
            head = handle.read(64)
    except OSError:
        return False
    return head.startswith((b'-----BEGIN ', b'PuTTY-User-Key-File', b'openssh-key-v1'))


# -- Dockerfiles -----------------------------------------------------------
def is_dockerfile(name):
    return name.startswith(('Dockerfile', 'Containerfile')) or name.endswith(('.Dockerfile', '.dockerfile'))


DISTRO_HINTS = [
    (r'bookworm', 'debian:bookworm'), (r'trixie', 'debian:trixie'), (r'bullseye', 'debian:bullseye'),
    (r'buster', 'debian:buster'), (r'jammy', 'ubuntu:jammy'), (r'noble', 'ubuntu:noble'),
    (r'focal', 'ubuntu:focal'), (r'plucky|questing|resolute', 'ubuntu:interim-or-newer'),
    (r'\bubi(\d+)', 'rhel:ubi{0}'), (r'alpine:?(\d+\.\d+)', 'alpine:{0}'), (r'\balpine\b', 'alpine'),
    (r'distroless', 'distroless'), (r'wolfi|chainguard', 'wolfi'),
]


def distro_flags(image):
    flags = []
    lowered = image.lower()
    m = re.match(r'^(?:docker\.io/)?(?:library/)?(debian|ubuntu|alpine):([\w.\-]+)', lowered)
    if m:
        flags.append(f'{m.group(1)}:{m.group(2)}')
    for pattern, hint in DISTRO_HINTS:
        hm = re.search(pattern, lowered)
        if hm:
            flag = hint.format(*hm.groups())
            if flag not in flags:
                flags.append(flag)
            if hint.startswith('alpine'):
                break
    return flags


def substitute(value, args):
    def repl(m):
        var = m.group(1) or m.group(3)
        default = m.group(2)
        if args.get(var):
            return args[var]
        if default is not None:
            return default
        return m.group(0)
    return re.sub(r'\$\{(\w+)(?::-([^}]*))?\}|\$(\w+)', repl, value)


def parse_dockerfile(d, text, ev):
    args, stages = {}, set()
    for n, line in lines(text):
        s = line.strip()
        m = re.match(r'^ARG\s+(\w+)(?:=(\S+))?', s, re.I)
        if m:
            if m.group(2) is not None:
                args.setdefault(m.group(1), m.group(2).strip('"\''))
            continue
        m = re.match(r'^ENV\s+.*\bGODEBUG\b', s, re.I)
        if m:
            continue  # handled by the settings scan
        m = re.match(r'^FROM\s+(?:--\S+\s+)*(\S+)(?:\s+AS\s+(\S+))?', s, re.I)
        if not m:
            continue
        ref = substitute(m.group(1), args)
        if m.group(2):
            stages.add(m.group(2).lower())
        if ref.lower() in stages or ref == 'scratch':
            continue
        ref = ref.split('@')[0]
        if '$' in ref:
            d.component(ref, 'base-image', 'container', None, ev(n), ['unresolved'])
            continue
        last = ref.rsplit('/', 1)[-1]
        version = last.split(':', 1)[1] if ':' in last else 'latest'
        d.component(ref, 'base-image', 'container', version, ev(n), distro_flags(ref))


# -- TLS terminators and infrastructure-as-code ----------------------------
K8S_KINDS = {'Ingress', 'Gateway', 'HTTPRoute', 'GRPCRoute', 'TLSRoute', 'Certificate', 'ClusterIssuer',
             'Issuer', 'IngressRoute', 'TLSOption', 'ServersTransport', 'VirtualService', 'DestinationRule',
             'PeerAuthentication', 'Middleware'}
TF_RESOURCES = re.compile(
    r'^\s*resource\s+"((?:aws_(?:a?lb_listener|lb|cloudfront_distribution|kms_key|acm_certificate|'
    r'api_gateway_domain_name|apigatewayv2_domain_name|transfer_server))|google_compute_ssl_policy|'
    r'google_kms_crypto_key|google_compute_target_https_proxy|azurerm_key_vault_key|azurerm_application_gateway|'
    r'azurerm_frontdoor\w*|azurerm_cdn_frontdoor\w*|cloudflare_zone_settings_override|cloudflare_zone_setting|'
    r'bunnynet_\w+|kubernetes_ingress\w*|helm_release)"\s+"([^"]+)"')


def wants_infra_scan(name):
    lowered = name.lower()
    return (name.startswith('Caddyfile') or lowered.endswith(('.caddyfile', '.conf', '.yaml', '.yml', '.tf',
                                                             '.toml'))
            or lowered in ('haproxy.cfg', 'sshd_config', 'ssh_config'))


def scan_infra(d, name, rel, text, ev):
    lowered = name.lower()
    if name.startswith('Caddyfile') or lowered.endswith('.caddyfile'):
        d.component('caddy', 'tls-terminator', 'caddy', None, ev(1))
        return
    if lowered == 'haproxy.cfg':
        d.component('haproxy', 'tls-terminator', 'haproxy', None, ev(1))
        return
    if lowered in ('sshd_config', 'ssh_config'):
        d.component('openssh', 'tls-terminator', 'ssh', None, ev(1))
        return
    if lowered.endswith('.conf'):
        m = re.search(r'^\s*(listen\s+\S*\s*443|ssl_certificate|server\s*\{|SSLEngine|<VirtualHost)', text,
                      re.M | re.I)
        if m:
            line = text.count('\n', 0, m.start()) + 1
            if 'sslengine' in m.group(1).lower() or 'virtualhost' in m.group(1).lower():
                server = 'apache'
            else:
                server = 'openresty' if 'openresty' in rel.lower() or 'lua_' in text else 'nginx'
            d.component(server, 'tls-terminator', server, None, ev(line))
        return
    if lowered.endswith('.tf'):
        for n, line in lines(text):
            m = TF_RESOURCES.match(line)
            if m:
                d.component(f'terraform:{m.group(1)}', 'iac', 'terraform', None, ev(n))
        return
    if lowered == 'chart.yaml':
        nm = re.search(r'^name:\s*(\S+)', text, re.M)
        vm = re.search(r'^version:\s*(\S+)', text, re.M)
        d.component(f'helm:{nm.group(1) if nm else "chart"}', 'iac', 'helm', vm.group(1) if vm else None, ev(1))
        for dep in re.finditer(r'^\s*-?\s*name:\s*(\S+)\s*\n\s*version:\s*["\']?([^"\'\s]+)', text, re.M):
            if dep.group(1) != (nm.group(1) if nm else None):
                line = text.count('\n', 0, dep.start()) + 1
                d.component(f'helm-dependency:{dep.group(1)}', 'iac', 'helm', dep.group(2), ev(line))
        return
    if lowered.endswith(('.yaml', '.yml')):
        for n, line in lines(text):
            m = re.match(r'^kind:\s*["\']?(\w+)', line)
            if m and m.group(1) in K8S_KINDS:
                d.component(f'k8s:{m.group(1)}', 'iac', 'kubernetes', None, ev(n))
            m = re.match(r'^\s*image:\s*["\']?([^"\'\s{}]+:[^"\'\s{}]+)', line)
            if m and re.search(r'caddy|nginx|openresty|traefik|envoy|haproxy|istio|linkerd|ingress', m.group(1)):
                d.component(m.group(1).split('@')[0], 'tls-terminator', 'container', m.group(1).rsplit(':', 1)[-1],
                            ev(n), distro_flags(m.group(1)))
        if lowered.startswith('traefik'):
            d.component('traefik', 'tls-terminator', 'traefik', None, ev(1))


# -- pinned TLS / SSH settings ---------------------------------------------
SETTINGS_SUFFIXES = ('.conf', '.cnf', '.cfg', '.rb', '.go', '.js', '.mjs', '.cjs', '.ts', '.py', '.java', '.kt',
                     '.cs', '.rs', '.php', '.yaml', '.yml', '.toml', '.tf', '.json', '.ex', '.exs', '.properties',
                     '.security', '.caddyfile')


def wants_settings_scan(name):
    lowered = name.lower()
    if lowered.endswith(('.min.js', '.map')):
        return False
    return (lowered.endswith(SETTINGS_SUFFIXES) or name.startswith('Caddyfile') or is_dockerfile(name)
            or lowered in ('sshd_config', 'ssh_config', 'haproxy.cfg'))


GROUP = 'groups'
PROTO = 'protocol'
KEX = 'kex'
SETTING_PATTERNS = [
    ('ssl_ecdh_curve', GROUP, r'\bssl_ecdh_curve\s+([^;]+);'),
    ('ssl_conf_command', GROUP, r'\bssl_conf_command\s+(?:Groups|Curves)\s+([^;]+);'),
    ('ssl_protocols', PROTO, r'\b(?:proxy_|grpc_)?ssl_protocols\s+([^;]+);'),
    ('SSLOpenSSLConfCmd', GROUP, r'\bSSLOpenSSLConfCmd\s+(?:Curves|Groups)\s+(\S+)'),
    ('SSLProtocol', PROTO, r'\bSSLProtocol\s+(.+)$'),
    ('haproxy curves', GROUP, r'\b(?:ssl-default-(?:bind|server)-)?curves\s+(\S+)'),
    ('caddy curves', GROUP, r'^\s*curves\s+([^\n{]+)'),
    ('ecdhCurve', GROUP, r'''\becdhCurve\s*[:=]\s*['"`]([^'"`]+)'''),
    ('minVersion', PROTO, r'''\b(?:minVersion|secureProtocol)\s*[:=]\s*['"`]([^'"`]+)'''),
    ('CurvePreferences', GROUP, r'\bCurvePreferences\s*[:=]\s*\[\]tls\.CurveID\s*\{([^}]*)\}'),
    ('GODEBUG', 'godebug', r'(GODEBUG\b.*?tlsmlkem=0)'),
    ('ruby ssl groups', GROUP, r'''\.(?:ecdh_curves|groups)\s*=\s*['"]([^'"]+)'''),
    ('ruby ssl_version', PROTO, r'''\b(?:ssl_version|min_version)\]?\s*(?:=>|[:=])\s*:?["']?((?:OpenSSL::SSL::)?'''
                                r'''(?:TLS1(?:_[123])?_VERSION|TLSv1(?:_[123])?|SSLv[23]|TLSv1\.[0-3]))\b'''),
    ('set_ecdh_curve', GROUP, r'''\bset_ecdh_curve\(\s*['"]([^'"]+)'''),
    ('python legacy protocol', PROTO, r'\b(ssl\.PROTOCOL_TLSv1(?:_1)?)\b'),
    ('jdk.tls.namedGroups', GROUP, r'''\bjdk\.tls\.namedGroups\s*[=,]\s*["']?([^"'\s)]+)'''),
    ('ingress-nginx ssl-ecdh-curve', GROUP, r'''\bssl-ecdh-curve["']?\s*:\s*["']?([^"'\n]+)'''),
    ('ingress-nginx ssl-protocols', PROTO, r'''\bssl-protocols["']?\s*:\s*["']?([^"'\n]+)'''),
    ('curvePreferences', GROUP, r'''\bcurvePreferences\s*[:=]\s*\[?([^\]\n]+)'''),
    ('ecdh_curves', GROUP, r'''\becdh_curves\s*:\s*\[?([^\]\n]+)'''),
    ('openssl.cnf Groups', GROUP, r'^\s*(?:Groups|Curves)\s*=\s*(\S+)'),
    ('KexAlgorithms', KEX, r'^\s*KexAlgorithms\s+(\S+)'),
    ('ssl_policy', 'policy', r'''\bssl_policy\s*=\s*["']([^"']+)'''),
    ('min_tls_version', PROTO, r'''\b(?:minimum_protocol_version|min_tls_version)\s*=\s*["']([^"']+)'''),
    ('kms key spec', 'policy', r'''\b(?:customer_master_key_spec|key_spec)\s*=\s*["']([^"']+)'''),
]
LEGACY_PROTOCOLS = re.compile(r'^(SSLv2|SSLv3|TLSv1|TLSv1\.1|TLSv1_1|TLS1_VERSION|TLS1_1_VERSION|TLSv1_method|'
                              r'TLSv1_1_method|PROTOCOL_TLSv1|PROTOCOL_TLSv1_1|TLS1|TLS1_1|1\.0|1\.1)$', re.I)


def group_flags(value):
    tokens = [t for t in re.split(r'[\s:,"\'\[\]]+', value) if t]
    tokens = [re.sub(r'^(tls\.|OpenSSL::SSL::)', '', t) for t in tokens]
    flags = []
    pq = [t for t in tokens if re.search(r'mlkem|kyber', t, re.I)]
    keywords = [t for t in tokens if t.lower() in ('auto', 'default')]
    classical = [t for t in tokens if t not in pq and t not in keywords]
    if pq:
        flags.append('pq-group')
    if any(t.lower() == 'default' for t in tokens):
        flags.append('default-keyword')
    if not pq and not keywords:
        flags.append('classical-only')
    if pq and not classical and not keywords:
        flags.append('no-classical-fallback')
    return flags


def setting_flags(kind, value):
    if kind == GROUP:
        return group_flags(value)
    if kind == PROTO:
        tokens = [t.split('::')[-1].lstrip('+') for t in re.split(r'[\s,:"\']+', value) if t]
        enabled = [t for t in tokens if not t.startswith('-')]
        return ['legacy-protocol'] if any(LEGACY_PROTOCOLS.match(t) for t in enabled) else []
    if kind == KEX:
        return ['pq-group'] if re.search(r'mlkem|sntrup', value, re.I) else ['classical-only']
    if kind == 'godebug':
        return ['pq-disabled']
    if kind == 'policy':
        return ['pq-group'] if re.search(r'PQ|ML[-_]?KEM|ML[-_]?DSA', value, re.I) else []
    return []


SETTINGS_PREFILTER = re.compile(
    r'ssl_|SSL|curve|Curve|ecdh|groups|Groups|minVersion|secureProtocol|GODEBUG|ssl_version|min_version|'
    r'PROTOCOL_TLS|namedGroups|ssl-|KexAlgorithms|policy|tls_version|key_spec')
TEST_PATH = re.compile(r'(^|/)(spec|specs|test|tests|__tests__|testdata|fixtures)/|_test\.go$|_spec\.rb$|\.test\.[jt]s$')


def join_continuation(all_lines, idx, limit=20):
    """Fold a group list written over several lines (gofmt CurveID{...}, YAML '- item' lists) into one line."""
    line = all_lines[idx]
    stripped = line.rstrip()
    following = all_lines[idx + 1: idx + 1 + limit]
    if re.search(r'CurveID\s*\{[^}]*$', stripped):
        parts = [stripped]
        for nxt in following:
            parts.append(nxt.strip())
            if '}' in nxt:
                break
        return ' '.join(parts)
    if re.search(r'(curvePreferences|ecdh_curves)\s*:\s*$', stripped):
        items = []
        for nxt in following:
            m = re.match(r'^\s*-\s*["\']?([^"\'\s#]+)', nxt)
            if not m:
                break
            items.append(m.group(1))
        if items:
            return f"{stripped} [{', '.join(items)}]"
    return line


def scan_tls_settings(d, name, text, ev):
    if not SETTINGS_PREFILTER.search(text):
        return
    is_test = bool(TEST_PATH.search(ev(0).split(':', 1)[1].rsplit(':', 1)[0]))
    is_caddy = name.startswith('Caddyfile') or name.lower().endswith('.caddyfile')
    all_lines = text.splitlines()
    for n, line in enumerate(all_lines, 1):
        if len(line) > 2000 or not SETTINGS_PREFILTER.search(line):
            continue
        line = join_continuation(all_lines, n - 1)
        for setting, kind, pattern in SETTING_PATTERNS:
            if setting == 'caddy curves' and not is_caddy:
                continue
            if setting == 'haproxy curves' and (is_caddy or not name.lower().endswith(('.cfg', '.conf'))):
                continue
            if setting == 'openssl.cnf Groups' and not name.lower().endswith(('.cnf', '.conf')):
                continue
            m = re.search(pattern, line)
            if not m:
                continue
            value = m.group(1).strip()
            flags = setting_flags(kind, value) + (['test-code'] if is_test else [])
            d.tls_settings.append({'setting': setting, 'value': value[:200], 'evidence': ev(n), 'flags': flags})
            break


# -- probes and research targets -------------------------------------------
IMAGE_PROBES = [
    (r'(^|/)ruby:', "ruby -ropenssl -e 'puts OpenSSL::OPENSSL_LIBRARY_VERSION'"),
    (r'(^|/)node:', 'node -p process.versions.openssl'),
    (r'(^|/)python:', "python3 -c 'import ssl; print(ssl.OPENSSL_VERSION)'"),
    (r'(^|/)golang:', 'go version'),
    (r'(^|/)caddy:', 'caddy version'),
    (r'openresty', 'openresty -V'),
    (r'(^|/)nginx:', 'nginx -V'),
    (r'(^|/)(eclipse-temurin|openjdk|amazoncorretto):', 'java -version'),
    (r'(^|/)php:', "php -r 'echo OPENSSL_VERSION_TEXT, PHP_EOL;'"),
]
RUNTIME_PROBES = {
    'ruby': "ruby -ropenssl -e 'puts RUBY_VERSION, OpenSSL::OPENSSL_LIBRARY_VERSION, OpenSSL::VERSION'",
    'node': "node -p \"process.version + ' ' + process.versions.openssl\"",
    'go': 'go version',
    'python': "python3 -c 'import ssl, sys; print(sys.version.split()[0], ssl.OPENSSL_VERSION)'",
    'java': 'java -version',
    'dotnet': 'dotnet --info',
    'swift': 'swift --version',
    'php': "php -r 'echo PHP_VERSION, \" \", OPENSSL_VERSION_TEXT, PHP_EOL;'",
    'rust': 'cargo tree -i rustls -e features',
    'elixir': "elixir -e ':crypto.info_lib() |> IO.inspect()'",
    'erlang': "erl -noshell -eval 'io:format(\"~p~n\", [crypto:info_lib()]), halt().'",
}
TERMINATOR_PROBES = {
    'caddy': 'caddy version   # on the host or image that runs Caddy',
    'nginx': 'nginx -V 2>&1 | grep -i openssl',
    'openresty': 'openresty -V 2>&1 | grep -i openssl',
    'apache': 'apachectl -V; openssl version',
    'haproxy': 'haproxy -vv | grep -i openssl',
    'openssh': 'ssh -V; ssh -Q kex',
    'traefik': 'traefik version',
}


def build_probes(components, tls_settings):
    probes, seen = [], set()

    def add(command, why):
        if command not in seen:
            seen.add(command)
            probes.append({'command': command, 'why': why})

    for c in components:
        if c['kind'] == 'base-image' and c['version'] is not None:
            inner = next((cmd for pat, cmd in IMAGE_PROBES if re.search(pat, c['name'])),
                         "sh -c 'openssl version 2>/dev/null; cat /etc/os-release'")
            add(f"docker run --rm {c['name']} {inner}",
                f"crypto library inside {c['name']} ({c['evidence']}); pulls the image if it is not local")
        elif c['kind'] == 'runtime' and c['name'] in RUNTIME_PROBES:
            add(RUNTIME_PROBES[c['name']], f"local {c['name']} and its linked TLS library (dev machine, not prod)")
        elif c['kind'] == 'tls-terminator' and c['name'] in TERMINATOR_PROBES:
            add(TERMINATOR_PROBES[c['name']], f"{c['name']} version and linked TLS library ({c['evidence']})")
    if any(s['setting'] == 'KexAlgorithms' for s in tls_settings):
        add('ssh -Q kex', 'key exchange algorithms supported by the local OpenSSH')
    return probes


def build_research_targets(components):
    targets, seen = [], set()
    for c in components:
        flags = c.get('flags', [])
        if 'not-quantum-relevant' in flags or 'unresolved' in flags or c['name'].startswith('helm:'):
            continue
        subject = (c['kind'], c['name'], c['version'])
        if subject in seen:
            continue  # first evidence location is enough
        seen.add(subject)
        version = c['version'] or 'version unknown'
        label = c['name'] if c['kind'] == 'base-image' else f"{c['name']} {version}"
        if c['kind'] in ('runtime', 'base-image', 'tls-terminator'):
            targets.append(f"{label}: does its TLS stack negotiate X25519MLKEM768 by default, "
                           f"and from which version? ({c['evidence']})")
        elif c['kind'] == 'package':
            targets.append(f"{c['ecosystem']} {c['name']} {version}: ML-KEM / ML-DSA / hybrid TLS support, "
                           f"and which crypto backend it uses ({c['evidence']})")
        elif c['kind'] == 'iac':
            targets.append(f"{c['name']}: does the controller or provider in use offer a post-quantum TLS or "
                           f"key policy? ({c['evidence']})")
    return list(dict.fromkeys(targets))


JSON_CAP = 1000


def detect(roots):
    """roots: list of (label, path). Returns the detection result dict."""
    d = Detector()
    for label, root in roots:
        d.scan_root(label, root)
    result = {
        'roots': [{'label': label, 'path': str(Path(root).resolve())} for label, root in roots],
        'components': d.components,
        'tls_settings': d.tls_settings,
        'key_material': d.key_material,
        'probes': build_probes(d.components, d.tls_settings),
        'research_targets': build_research_targets(d.components),
        'skipped': d.skipped,
        'truncated': {},
    }
    for key in ('components', 'tls_settings', 'key_material', 'probes', 'research_targets'):
        if len(result[key]) > JSON_CAP:
            result['truncated'][key] = len(result[key]) - JSON_CAP
            result[key] = result[key][:JSON_CAP]
    return result


# -- markdown output -------------------------------------------------------
MD_CAP = 40


def md_escape(value):
    return str(value if value is not None else '—').replace('|', '\\|').replace('\n', ' ')


def render_markdown(result):
    out = ['# Stack detection', '']
    out.append('Roots: ' + ', '.join(f"`{r['label']}` ({r['path']})" for r in result['roots']))
    skipped = {k: v for k, v in result['skipped'].items() if v}
    if skipped:
        out.append('Skipped files: ' + ', '.join(f'{k} {v}' for k, v in skipped.items()))
    if result.get('truncated'):
        out.append('JSON lists truncated: ' + ', '.join(f'{k} +{v}' for k, v in result['truncated'].items()))
    out += ['', '## Components', '']
    by_kind = {}
    for c in result['components']:
        by_kind.setdefault(c['kind'], []).append(c)
    for kind in ('runtime', 'base-image', 'tls-terminator', 'iac', 'package'):
        items = by_kind.get(kind, [])
        if not items:
            continue
        out += [f'### {kind}', '', '| name | version | evidence | flags |', '|---|---|---|---|']
        for c in items[:MD_CAP]:
            out.append(f"| {md_escape(c['name'])} | {md_escape(c['version'])} | `{c['evidence']}` | "
                       f"{md_escape(', '.join(c.get('flags', [])) or '')} |")
        if len(items) > MD_CAP:
            out.append(f'\n_{len(items) - MD_CAP} more {kind} entries; use --format json for all._')
        out.append('')
    sections = [
        ('TLS settings', result['tls_settings'], '| setting | value | flags | evidence |\n|---|---|---|---|',
         lambda s: f"| {s['setting']} | `{md_escape(s['value'])}` | {', '.join(s['flags'])} | `{s['evidence']}` |"),
        ('Key material', result['key_material'],
         'Paths and PEM labels only. Never open, print or commit these files.\n\n| file | label |\n|---|---|',
         lambda k: f"| `{k['evidence']}` | {k['label']} |"),
        ('Probes', result['probes'], 'Suggestions; the agent decides what to run.\n',
         lambda p: f"- `{p['command']}` — {p['why']}"),
        ('Research targets', result['research_targets'], '', lambda t: f'- {t}'),
    ]
    for title, items, header, row in sections:
        out += [f'## {title}', '']
        if not items:
            out += ['None found.', '']
            continue
        if header:
            out.append(header)
        out += [row(i) for i in items[:MD_CAP]]
        if len(items) > MD_CAP:
            out.append(f'\n_{len(items) - MD_CAP} more; use --format json for all._')
        out.append('')
    return '\n'.join(out)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('primary')
    parser.add_argument('--related', action='append', default=[], metavar='PATH')
    parser.add_argument('--format', choices=('json', 'markdown'), default='markdown')
    args = parser.parse_args(argv)
    roots = []
    for raw in [args.primary] + args.related:
        path = Path(raw)
        if not path.is_dir():
            parser.error(f'not a directory: {raw}')
        roots.append((path.resolve().name, path))
    result = detect(roots)
    print(json.dumps(result, indent=2) if args.format == 'json' else render_markdown(result))
    return 0


if __name__ == '__main__':
    sys.exit(main())
