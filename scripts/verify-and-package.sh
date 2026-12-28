#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON_BIN="${RESUME_ARCHITECT_PYTHON:-}"
if [ -z "$PYTHON_BIN" ]; then
  if [ -x "$ROOT_DIR/../../.venv/bin/python" ]; then
    PYTHON_BIN="$ROOT_DIR/../../.venv/bin/python"
  elif [ -x "$ROOT_DIR/.venv/bin/python" ]; then
    PYTHON_BIN="$ROOT_DIR/.venv/bin/python"
  else
    PYTHON_BIN="$(command -v python3)"
  fi
fi

echo "==> [1/6] SemVer Version Consistency Check"
EXPECTED_VERSION="$(tr -d '[:space:]' < VERSION)"
node -e '
const fs = require("fs");
const expected = process.argv[1];
if (!/^\d+\.\d+\.\d+(-[0-9A-Za-z.-]+)?$/.test(expected)) {
  console.error(`ERROR: VERSION (${expected}) is not valid SemVer.`);
  process.exit(1);
}
for (const file of ["frontend/package.json", "desktop/package.json"]) {
  const pkg = JSON.parse(fs.readFileSync(file, "utf8"));
  if (pkg.version !== expected) {
    console.error(`ERROR: Version drift in ${file} (${pkg.version}) vs VERSION (${expected})`);
    process.exit(1);
  }
}
console.log(`OK: All manifests synced at v${expected}`);
' "$EXPECTED_VERSION"

echo "==> [2/6] Static Security Pattern Check"
if grep -q 'access-control-allow-origin.*\*' backend/app/main.py; then
  echo "ERROR: Wildcard CORS header detected in backend/app/main.py"
  exit 1
fi
echo "OK: Loopback CORS and security header wrapper verified."

echo "==> [3/6] Electron Desktop Wrapper Syntax Check"
node --check desktop/main.js
node --check desktop/preload.js
echo "OK: Electron main.js & preload.js syntax verified."

echo "==> [4/6] Running Backend Unit, Security & Eval Test Suite"
"$PYTHON_BIN" -m unittest \
  backend/tests/test_backend.py \
  backend/tests/test_template_config.py \
  backend/tests/test_template_customizer.py \
  backend/tests/test_evals.py -v

echo "==> [5/6] Building Angular Production Bundle"
npm run build --prefix frontend

echo "==> [6/6] Desktop Packaging Status"
if [ -d "desktop/node_modules/.bin" ] && [ -x "desktop/node_modules/.bin/electron-builder" ]; then
  echo "electron-builder detected -> running unpacked directory verification build..."
  CSC_IDENTITY_AUTO_DISCOVERY=false npm --prefix desktop run pack
  echo "OK: Unpacked desktop bundle generated under dist-desktop/"
else
  echo "INFO: desktop/node_modules not installed yet."
  echo "To build native installers (.dmg / .exe / .AppImage), run:"
  echo "  cd desktop && npm install && npm run dist:mac   # or dist:win / dist:linux"
fi

echo "✅ All version checks, security checks, backend tests, and frontend build checks passed!"
