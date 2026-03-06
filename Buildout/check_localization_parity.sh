#!/bin/bash

# Check that all .lproj/Localizable.strings files have the same keys
# Only runs if localization files are being committed

set -e

# Configuration - set via environment variables or use defaults
RESOURCES_DIR="${RESOURCES_PATH:-Resources}"
STRICT_MODE=false
ALLOWLIST_PATH="${PARITY_ALLOWLIST_PATH:-Buildout/localization_parity_allowlist.txt}"
LANGUAGES="${LANGUAGES:-en,es,de,fr,ja,pt-BR,it,ko,zh-Hans,zh-Hant,ru,ar,hi}"

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --strict) STRICT_MODE=true; shift ;;
        --resources=*) RESOURCES_DIR="${1#*=}"; shift ;;
        *) shift ;;
    esac
done

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${GREEN}🌍 Checking Localization Key Parity${NC}"

# Check if any .lproj files are being committed
if ! git diff --cached --name-only 2>/dev/null | grep -q "\.lproj/Localizable\.strings"; then
    echo "ℹ️  No localization files modified. Skipping parity check."
    exit 0
fi

echo "📝 Localization files modified - verifying key parity..."

if [ "$STRICT_MODE" = true ]; then
    export STRICT_MODE=true
fi

export PARITY_ALLOWLIST_PATH="$ALLOWLIST_PATH"
export RESOURCES_PATH="$RESOURCES_DIR"
export LANGUAGES="$LANGUAGES"

# Use Python for robust .strings parsing
python3 << 'PYEOF'
import sys
import re
import pathlib
import os
import fnmatch

RESOURCES = pathlib.Path(os.environ.get('RESOURCES_PATH', 'Resources'))
LANGUAGES = os.environ.get('LANGUAGES', 'en,es,de,fr,ja,pt-BR,it,ko,zh-Hans,zh-Hant,ru,ar,hi').split(',')
ALLOWLIST_PATH = pathlib.Path(os.getenv("PARITY_ALLOWLIST_PATH", "Buildout/localization_parity_allowlist.txt"))

def load_keys(file_path):
    """Load keys from .strings file"""
    if not file_path.exists():
        return set()

    content = file_path.read_text(encoding='utf-8')
    pattern = r'"([^"]+)"\s*=\s*".*";'
    return set(re.findall(pattern, content))

def load_allowlist(path):
    """Load fnmatch-style patterns from allowlist file."""
    if not path.exists():
        return []
    patterns = []
    for line in path.read_text(encoding='utf-8').splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        patterns.append(stripped)
    return patterns

def filter_allowed(keys, patterns):
    if not patterns:
        return keys
    return {k for k in keys if not any(fnmatch.fnmatch(k, p) for p in patterns)}

# Load keys for each language
all_keys = {}
for lang in LANGUAGES:
    file_path = RESOURCES / f"{lang}.lproj" / "Localizable.strings"
    all_keys[lang] = load_keys(file_path)

# Find base language (first in list) as baseline
base_lang = LANGUAGES[0]
en_keys = all_keys.get(base_lang, set())
if not en_keys:
    print(f"❌ {base_lang} localization file not found or empty!")
    sys.exit(1)

print(f"📊 {base_lang} baseline: {len(en_keys)} keys")

allow_patterns = load_allowlist(ALLOWLIST_PATH)
if allow_patterns:
    print(f"📎 Applying parity allowlist: {ALLOWLIST_PATH} ({len(allow_patterns)} pattern(s))")

# Check each language
issues = []
for lang in LANGUAGES:
    if lang == base_lang:
        continue

    lang_keys = all_keys[lang]
    missing = filter_allowed(en_keys - lang_keys, allow_patterns)
    extra = filter_allowed(lang_keys - en_keys, allow_patterns)

    if missing or extra:
        issues.append((lang, missing, extra))

if not issues:
    print("✅ All languages have matching keys!")
    sys.exit(0)

# Report issues
print("\n⚠️  Key mismatches found:\n")
for lang, missing, extra in issues:
    print(f"{lang}:")
    if missing:
        print(f"  Missing {len(missing)} keys: {', '.join(list(missing)[:3])}{'...' if len(missing) > 3 else ''}")
    if extra:
        print(f"  Extra {len(extra)} keys: {', '.join(list(extra)[:3])}{'...' if len(extra) > 3 else ''}")

# In strict mode, fail the commit
if os.getenv('STRICT_MODE') == 'true':
    print("\n❌ Key parity check FAILED (strict mode)")
    sys.exit(1)
else:
    print("\n⚠️  Key parity issues found (non-strict - commit allowed)")
    print("💡 Run: python3 localization_manager.py analyze")
    sys.exit(0)
PYEOF

exit_code=$?

exit $exit_code
