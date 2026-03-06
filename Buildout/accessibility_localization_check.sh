#!/bin/bash

# iOS Accessibility & Localization Compliance Checker
# Usage: ./accessibility_localization_check.sh [--strict] [--source-path=YourApp/]

set -e

# Configuration
SOURCE_PATH="${SOURCE_PATH:-.}"
STRICT_MODE=false

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --strict)
            STRICT_MODE=true
            shift
            ;;
        --source-path=*)
            SOURCE_PATH="${1#*=}"
            shift
            ;;
        *)
            echo "Usage: $0 [--strict] [--source-path=YourApp/]"
            exit 1
            ;;
    esac
done

echo -e "${BLUE}🌎 iOS Accessibility & Localization Compliance Checker${NC}"
echo "================================================================"
echo ""

# Check if source path exists
if [ ! -d "$SOURCE_PATH" ]; then
    echo -e "${RED}❌ Source path not found: $SOURCE_PATH${NC}"
    exit 1
fi

# Run hardcoded string detection
echo -e "${BLUE}🔍 Running hardcoded string detection...${NC}"
echo ""

if command -v python3 &> /dev/null; then
    if [ -f "scripts/check_localization.py" ]; then
        if [ "$STRICT_MODE" = true ]; then
            python3 scripts/check_localization.py --path "$SOURCE_PATH" --strict || true
        else
            python3 scripts/check_localization.py --path "$SOURCE_PATH" || true
        fi
    else
        echo -e "${YELLOW}⚠️  scripts/check_localization.py not found${NC}"
    fi
else
    echo -e "${YELLOW}⚠️  Python3 not found, skipping hardcoded string check${NC}"
fi

echo ""

# Run accessibility check
echo -e "${BLUE}♿ Running accessibility check...${NC}"
echo ""

if [ -f "scripts/accessibility-check.sh" ]; then
    export SOURCE_PATH="$SOURCE_PATH"
    bash scripts/accessibility-check.sh || true
else
    echo -e "${YELLOW}⚠️  scripts/accessibility-check.sh not found${NC}"
fi

echo ""

# Summary
echo "=========================================="
echo -e "${BLUE}📋 SUMMARY${NC}"
echo "=========================================="

if [ "$STRICT_MODE" = true ]; then
    echo -e "${YELLOW}⚠️  Strict mode enabled - review any errors above${NC}"
else
    echo -e "${GREEN}✅ Checks completed (non-strict mode)${NC}"
    echo -e "${YELLOW}💡 Tip: Run with --strict before release branches${NC}"
fi
