#!/usr/bin/env bash
set -euo pipefail

# Bump and synchronize Semantic Versioning across VERSION, frontend/package.json, desktop/package.json, and CHANGELOG.md.
# Usage:
#   ./scripts/bump-version.sh <major|minor|patch|X.Y.Z[-prerelease]> [--tag]

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

if [ $# -lt 1 ]; then
  echo "Usage: $0 <major|minor|patch|X.Y.Z[-prerelease]> [--tag]"
  exit 1
fi

BUMP_ARG="$1"
DO_TAG="${2:-}"
CURRENT_VERSION="$(tr -d '[:space:]' < VERSION)"

if ! [[ "$CURRENT_VERSION" =~ ^([0-9]+)\.([0-9]+)\.([0-9]+)(-[0-9A-Za-z.-]+)?$ ]]; then
  echo "ERROR: Invalid current VERSION '$CURRENT_VERSION'"
  exit 1
fi

MAJOR="${BASH_REMATCH[1]}"
MINOR="${BASH_REMATCH[2]}"
PATCH="${BASH_REMATCH[3]}"

case "$BUMP_ARG" in
  major)
    NEW_VERSION="$((MAJOR + 1)).0.0"
    ;;
  minor)
    NEW_VERSION="${MAJOR}.$((MINOR + 1)).0"
    ;;
  patch)
    NEW_VERSION="${MAJOR}.${MINOR}.$((PATCH + 1))"
    ;;
  *)
    NEW_VERSION="${BUMP_ARG#v}"
    if ! [[ "$NEW_VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.-]+)?$ ]]; then
      echo "ERROR: Invalid target version '$BUMP_ARG'. Expected SemVer X.Y.Z or major|minor|patch."
      exit 1
    fi
    ;;
esac

echo "==> Updating version: $CURRENT_VERSION -> $NEW_VERSION"
printf '%s\n' "$NEW_VERSION" > VERSION

node -e '
const fs = require("fs");
const newVer = process.argv[1];
for (const pkgPath of ["frontend/package.json", "desktop/package.json"]) {
  const pkg = JSON.parse(fs.readFileSync(pkgPath, "utf8"));
  pkg.version = newVer;
  fs.writeFileSync(pkgPath, JSON.stringify(pkg, null, 2) + "\n", "utf8");
}
for (const lockPath of ["frontend/package-lock.json", "desktop/package-lock.json"]) {
  if (!fs.existsSync(lockPath)) continue;
  const lock = JSON.parse(fs.readFileSync(lockPath, "utf8"));
  lock.version = newVer;
  if (lock.packages && lock.packages[""]) {
    lock.packages[""].version = newVer;
  }
  fs.writeFileSync(lockPath, JSON.stringify(lock, null, 2) + "\n", "utf8");
}
' "$NEW_VERSION"

TODAY="$(date +%Y-%m-%d)"
node -e '
const fs = require("fs");
const [ver, today] = process.argv.slice(1);
let log = fs.readFileSync("CHANGELOG.md", "utf8");
if (!log.includes(`## [${ver}]`)) {
  log = log.replace(
    "## [Unreleased]\n",
    `## [Unreleased]\n\n## [${ver}] - ${today}\n\n### Changed\n- Release v${ver}.\n`
  );
  fs.writeFileSync("CHANGELOG.md", log, "utf8");
}
' "$NEW_VERSION" "$TODAY"

echo "OK: Synchronized VERSION, frontend/package.json, desktop/package.json, and CHANGELOG.md to v$NEW_VERSION"

if [ "$DO_TAG" = "--tag" ]; then
  git add VERSION frontend/package.json desktop/package.json CHANGELOG.md
  git commit -m "chore(release): bump version to v${NEW_VERSION}"
  git tag -a "v${NEW_VERSION}" -m "Release v${NEW_VERSION}"
  echo "OK: Created commit and annotated tag v${NEW_VERSION}. Run: git push origin main --tags"
fi
