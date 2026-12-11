#!/usr/bin/env bash
# check_tls.sh - which key exchange does a TLS endpoint negotiate, and does it accept hybrid post-quantum?
# Part of the post-quantum-ready skill. Read-only: performs TLS handshakes and sends no application data.
#
# Usage: check_tls.sh HOST[:PORT] [--servername NAME] [--starttls PROTO] [--profile commercial|cnsa]
#   HOST may be a name, IPv4 or [IPv6]. PORT defaults to 443, or to the STARTTLS protocol's port.
#   --starttls  postgres|mysql|smtp|imap|ldap (upgrade a plaintext session first)
#   --profile   commercial (default): test X25519MLKEM768
#               cnsa: test SecP384r1MLKEM1024 (CNSA 2.0 accepts ML-KEM-1024, not X25519MLKEM768)
#   OPENSSL=/path/to/openssl picks the binary; it must be OpenSSL 3.5 or newer.
#
# Exit codes: 0  PQ hybrid accepted and classical-only clients still connect
#             1  PQ hybrid not accepted, or classical-only clients fail
#             2  usage error, or no OpenSSL 3.5+ available locally
#             3  no handshake succeeded at all

set -u

usage() {
  sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//' >&2
  exit 2
}
die() {
  echo "error: $*" >&2
  exit 2
}

target="" sni="" starttls="" profile="commercial"
while [ $# -gt 0 ]; do
  case "$1" in
    -h | --help) usage ;;
    --servername) [ $# -ge 2 ] || die "--servername needs a value"; sni="$2"; shift 2 ;;
    --starttls) [ $# -ge 2 ] || die "--starttls needs a value"; starttls="$2"; shift 2 ;;
    --profile) [ $# -ge 2 ] || die "--profile needs a value"; profile="$2"; shift 2 ;;
    -*) die "unknown option: $1" ;;
    *) [ -z "$target" ] || die "only one target allowed"; target="$1"; shift ;;
  esac
done
[ -n "$target" ] || usage

case "$starttls" in
  "") default_port=443 ;;
  postgres) default_port=5432 ;;
  mysql) default_port=3306 ;;
  smtp) default_port=587 ;;
  imap) default_port=143 ;;
  ldap) default_port=389 ;;
  *) die "unsupported --starttls '$starttls' (use postgres, mysql, smtp, imap or ldap)" ;;
esac

case "$profile" in
  commercial) pq_group="X25519MLKEM768" ;;
  cnsa) pq_group="SecP384r1MLKEM1024" ;;
  *) die "unsupported --profile '$profile' (use commercial or cnsa)" ;;
esac

if [[ "$target" =~ ^\[([0-9A-Fa-f:.]+)\](:([0-9]+))?$ ]]; then
  host="${BASH_REMATCH[1]}"
  port="${BASH_REMATCH[3]:-$default_port}"
  connect="[$host]:$port"
elif [[ "$target" =~ ^([^:/[:space:]]+)(:([0-9]+))?$ ]]; then
  host="${BASH_REMATCH[1]}"
  port="${BASH_REMATCH[3]:-$default_port}"
  connect="$host:$port"
else
  die "expected HOST[:PORT], got '$target'"
fi
[ -n "$sni" ] || sni="$host"

openssl_ok() {
  local version
  version="$("$1" version 2>/dev/null)" || return 1
  [[ "$version" =~ ^OpenSSL\ ([0-9]+)\.([0-9]+) ]] || return 1
  [ "${BASH_REMATCH[1]}" -gt 3 ] || { [ "${BASH_REMATCH[1]}" -eq 3 ] && [ "${BASH_REMATCH[2]}" -ge 5 ]; }
}

find_openssl() {
  local candidate
  for candidate in "${OPENSSL:-}" openssl /opt/homebrew/opt/openssl@3/bin/openssl \
    /usr/local/opt/openssl@3/bin/openssl /usr/bin/openssl; do
    [ -n "$candidate" ] || continue
    command -v "$candidate" >/dev/null 2>&1 || continue
    if openssl_ok "$candidate"; then
      echo "$candidate"
      return 0
    fi
  done
  return 1
}

ossl="$(find_openssl)" || die "need OpenSSL 3.5+ locally (found: $(openssl version 2>/dev/null || echo none)).
       macOS: brew install openssl@3, then OPENSSL=\$(brew --prefix openssl@3)/bin/openssl $0 ..."

with_timeout() {
  if command -v timeout >/dev/null 2>&1; then
    timeout 15 "$@"
  elif command -v perl >/dev/null 2>&1; then
    perl -e 'alarm 15; exec @ARGV' -- "$@"
  else
    "$@"
  fi
}

# handshake GROUPS -> "OK <group> <protocol>" or "FAIL <reason>"
handshake() {
  local args=(s_client -connect "$connect" -servername "$sni" -brief)
  [ -n "$starttls" ] && args+=(-starttls "$starttls")
  [ -n "$1" ] && args+=(-groups "$1")
  local out proto group reason
  out="$(with_timeout "$ossl" "${args[@]}" </dev/null 2>&1)"
  proto="$(printf '%s\n' "$out" | sed -n 's/^Protocol version: *//p' | head -n 1)"
  group="$(printf '%s\n' "$out" | sed -n 's/^Negotiated TLS1\.3 group: *//p' | head -n 1)"
  [ -n "$group" ] || group="$(printf '%s\n' "$out" | sed -En 's/^(Peer|Server) Temp Key: *([^,]*).*/\2/p' | head -n 1)"
  if [ -n "$proto" ]; then
    echo "OK ${group:-unknown} $proto"
    return
  fi
  reason="$(printf '%s\n' "$out" | grep -Eim 1 'alert|error|refused|timed out|unknown|no route|failure' | cut -c1-140)"
  echo "FAIL ${reason:-no handshake}"
}

printf 'Target %s (SNI %s%s), profile %s, %s\n\n' "$connect" "$sni" "${starttls:+, STARTTLS $starttls}" \
  "$profile" "$("$ossl" version | cut -d' ' -f1-2)"

r_default="$(handshake "")"
r_pq="$(handshake "$pq_group")"
r_classic="$(handshake "X25519:P-256:P-384")"
printf '%-10s %s\n' "default:" "$r_default" "pq-only:" "$r_pq" "classical:" "$r_classic"
echo

if [[ "$r_default" == FAIL* && "$r_pq" == FAIL* && "$r_classic" == FAIL* ]]; then
  echo "RESULT: no TLS handshake succeeded with $connect. Check host, port and STARTTLS protocol."
  exit 3
fi
if [[ "$r_pq" == OK* && "$r_pq" == *MLKEM* ]]; then
  if [[ "$r_classic" == OK* ]]; then
    echo "RESULT: PASS - $pq_group accepted; classical-only clients still connect."
    [[ "$r_default" == *MLKEM* ]] || echo "NOTE: this OpenSSL's default offer did not end on a PQ group; check the server's group preference."
    exit 0
  fi
  echo "RESULT: WARN - $pq_group accepted, but classical-only clients fail. Keep a classical fallback group."
  exit 1
fi
echo "RESULT: FAIL - $pq_group not accepted. Find the TLS library this endpoint links (see the infra recipes)"
echo "        and remove group-list overrides before upgrading anything."
exit 1
