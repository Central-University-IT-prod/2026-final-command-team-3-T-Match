#!/bin/sh
set -eu

BASE_URL="${FRONTEND_SERVER_URL:-http://nginx-test}"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

HEADERS_FILE="$TMP_DIR/headers.txt"
BODY_FILE="$TMP_DIR/body.txt"

fail() {
  echo "Smoke check failed: $1" >&2
  exit 1
}

request() {
  path="$1"
  method="$2"
  body="${3:-}"

  rm -f "$HEADERS_FILE" "$BODY_FILE"

  if [ -n "$body" ]; then
    STATUS_CODE="$(
      curl -sS \
        -o "$BODY_FILE" \
        -D "$HEADERS_FILE" \
        -w '%{http_code}' \
        -X "$method" \
        -H 'Content-Type: application/json' \
        --data "$body" \
        "$BASE_URL$path"
    )"
  else
    STATUS_CODE="$(
      curl -sS \
        -o "$BODY_FILE" \
        -D "$HEADERS_FILE" \
        -w '%{http_code}' \
        -X "$method" \
        "$BASE_URL$path"
    )"
  fi
}

assert_status() {
  expected="$1"
  [ "$STATUS_CODE" = "$expected" ] || fail "expected HTTP $expected for request, got $STATUS_CODE"
}

assert_header_contains() {
  needle="$1"
  grep -i '^content-type:' "$HEADERS_FILE" | grep -F "$needle" >/dev/null \
    || fail "expected content-type containing '$needle'"
}

assert_body_contains() {
  needle="$1"
  grep -F "$needle" "$BODY_FILE" >/dev/null \
    || fail "expected response body to contain '$needle'"
}

echo "Checking frontend app shell..."
request "/" GET
assert_status "200"
assert_header_contains "text/html"
assert_body_contains '<div id="app"></div>'

echo "Checking frontend assets..."
request "/app.js" GET
assert_status "200"
assert_header_contains "javascript"

request "/styles.css" GET
assert_status "200"
assert_header_contains "css"

echo "Checking SPA fallback..."
request "/profile/some/deep/link" GET
assert_status "200"
assert_header_contains "text/html"
assert_body_contains '<script type="module" src="app.js"></script>'

echo "Checking unsupported method on root..."
request "/" POST '{"probe":true}'
assert_status "405"

echo "Frontend smoke checks passed."
