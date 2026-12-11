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
    '.terraform', '.gradle', '.idea', '.cache', 'bower_components',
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
        self.skipped = {'too_large': 0, 'unreadable': 0, 'file_limit': 0}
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
            self.component(name, 'package', ecosystem, version, evidence)

    def runtime(self, name, version, evidence):
        self.component(name, 'runtime', name, version, evidence)

    # -- walking ---------------------------------------------------------
    def scan_root(self, label, root):
        root = Path(root).resolve()
        count = 0
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
            for fname in sorted(filenames):
                path = Path(dirpath) / fname
                if path.is_symlink():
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
            return None
        return data.decode('utf-8', errors='replace')

    def scan_file(self, label, path, rel):
        name = path.name
        ev = lambda line: f'{label}:{rel}:{line}'  # noqa: E731
        handler = FILE_HANDLERS.get(name)
        if handler is None:
            for suffix, suffix_handler in SUFFIX_HANDLERS:
                if name.endswith(suffix):
                    handler = suffix_handler
                    break
        if handler is None:
            return
        limit = MAX_LOCKFILE if handler in LOCKFILE_HANDLERS else MAX_FILE
        text = self.read(path, limit)
        if text is None:
            return
        handler(self, text, ev, path)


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


def detect(roots):
    """roots: list of (label, path). Returns the detection result dict."""
    d = Detector()
    for label, root in roots:
        d.scan_root(label, root)
    return {
        'roots': [{'label': label, 'path': str(Path(root).resolve())} for label, root in roots],
        'components': d.components,
        'tls_settings': d.tls_settings,
        'key_material': d.key_material,
        'probes': [],
        'research_targets': [],
        'skipped': d.skipped,
    }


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
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
