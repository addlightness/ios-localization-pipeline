#!/bin/bash

# iOS Accessibility Check Script
# Run this script to identify common accessibility issues

# Configuration - set these environment variables or modify defaults
SOURCE_PATH="${SOURCE_PATH:-.}"
VIEWS_PATH="${VIEWS_PATH:-$SOURCE_PATH}"

echo "=========================================="
echo "iOS Accessibility Check"
echo "=========================================="
echo ""

# Colors for output
RED='\033[0;31m'
YELLOW='\033[1;33m'
GREEN='\033[0;32m'
NC='\033[0m' # No Color

cd "$(dirname "$0")/.."

TOTAL_ISSUES=0

# Check 1: Buttons without accessibility labels
echo "🔍 Checking for buttons without accessibility labels..."
if [ -d "$VIEWS_PATH" ]; then
  BUTTON_ISSUES=$(grep -r "Button(" "$VIEWS_PATH" --include="*.swift" 2>/dev/null | grep -v "accessibilityLabel" | grep -v "//" | wc -l)
  if [ "$BUTTON_ISSUES" -gt 0 ]; then
      echo -e "${YELLOW}⚠️  Found $BUTTON_ISSUES buttons without accessibilityLabel${NC}"
      grep -r "Button(" "$VIEWS_PATH" --include="*.swift" 2>/dev/null | grep -v "accessibilityLabel" | grep -v "//" | head -5
      TOTAL_ISSUES=$((TOTAL_ISSUES + BUTTON_ISSUES))
  else
      echo -e "${GREEN}✅ All buttons have accessibility labels${NC}"
  fi
else
  echo "⚠️  Views path not found: $VIEWS_PATH"
fi
echo ""

# Check 2: Images without accessibility
echo "🔍 Checking for images without accessibility..."
if [ -d "$VIEWS_PATH" ]; then
  IMAGE_ISSUES=$(grep -r "Image(" "$VIEWS_PATH" --include="*.swift" 2>/dev/null | grep -v "accessibility" | grep -v "//" | grep -v "Image(systemName:" | wc -l)
  if [ "$IMAGE_ISSUES" -gt 0 ]; then
      echo -e "${YELLOW}⚠️  Found $IMAGE_ISSUES Image views without accessibility configuration${NC}"
      TOTAL_ISSUES=$((TOTAL_ISSUES + IMAGE_ISSUES))
  else
      echo -e "${GREEN}✅ All images have accessibility configuration${NC}"
  fi
else
  echo "⚠️  Views path not found: $VIEWS_PATH"
fi
echo ""

# Check 3: Fixed-size fonts (no Dynamic Type)
echo "🔍 Checking for fixed-size fonts..."
if [ -d "$SOURCE_PATH" ]; then
  FONT_ISSUES=$(grep -r "Font.*size:" "$SOURCE_PATH" --include="*.swift" 2>/dev/null | grep -v "relativeTo" | grep -v "//" | wc -l)
  if [ "$FONT_ISSUES" -gt 0 ]; then
      echo -e "${YELLOW}⚠️  Found $FONT_ISSUES potential fixed-size fonts${NC}"
      echo "   (Check if these use relativeTo: for Dynamic Type support)"
      TOTAL_ISSUES=$((TOTAL_ISSUES + FONT_ISSUES))
  else
      echo -e "${GREEN}✅ All fonts support Dynamic Type${NC}"
  fi
else
  echo "⚠️  Source path not found: $SOURCE_PATH"
fi
echo ""

# Check 4: Interactive elements without hints
echo "🔍 Checking for complex buttons without hints..."
if [ -d "$VIEWS_PATH" ]; then
  HINT_ISSUES=$(grep -r "accessibilityLabel" "$VIEWS_PATH" --include="*.swift" 2>/dev/null | grep -v "accessibilityHint" | wc -l)
  if [ "$HINT_ISSUES" -gt 10 ]; then
      echo -e "${YELLOW}⚠️  Found $HINT_ISSUES elements with labels but no hints${NC}"
      echo "   (Consider adding hints for complex interactions)"
  fi
fi
echo ""

# Check 5: Decorative elements that should be hidden
echo "🔍 Checking for decorative images..."
if [ -d "$VIEWS_PATH" ]; then
  DECORATIVE_ISSUES=$(grep -r "Image(" "$VIEWS_PATH" --include="*.swift" 2>/dev/null | grep -v "accessibilityHidden" | grep -v "//" | wc -l)
  if [ "$DECORATIVE_ISSUES" -gt 20 ]; then
      echo -e "${YELLOW}⚠️  Found $DECORATIVE_ISSUES images without accessibilityHidden${NC}"
      echo "   (Verify these need to be announced by VoiceOver)"
  fi
fi
echo ""

# Check 6: Color contrast (basic check)
echo "🔍 Checking for color usage..."
if [ -d "$VIEWS_PATH" ]; then
  COLOR_ISSUES=$(grep -r "Color(" "$VIEWS_PATH" --include="*.swift" 2>/dev/null | grep -v "DesignTokens" | wc -l)
  if [ "$COLOR_ISSUES" -gt 0 ]; then
      echo -e "${YELLOW}⚠️  Found $COLOR_ISSUES hardcoded colors${NC}"
      echo "   (Use DesignTokens for consistent, accessible colors)"
  fi
fi
echo ""

# Check 7: Good accessibility examples
echo "🔍 Checking for good accessibility practices..."
if [ -d "$VIEWS_PATH" ]; then
  GOOD_LABELS=$(grep -r "accessibilityLabel" "$VIEWS_PATH" --include="*.swift" 2>/dev/null | wc -l)
  GOOD_HINTS=$(grep -r "accessibilityHint" "$VIEWS_PATH" --include="*.swift" 2>/dev/null | wc -l)
  GOOD_HIDDEN=$(grep -r "accessibilityHidden(true)" "$VIEWS_PATH" --include="*.swift" 2>/dev/null | wc -l)

  echo -e "${GREEN}✅ Found $GOOD_LABELS accessibilityLabel usages${NC}"
  echo -e "${GREEN}✅ Found $GOOD_HINTS accessibilityHint usages${NC}"
  echo -e "${GREEN}✅ Found $GOOD_HIDDEN decorative elements properly hidden${NC}"
fi
echo ""

# Summary
echo "=========================================="
echo "Summary"
echo "=========================================="
if [ $TOTAL_ISSUES -eq 0 ]; then
    echo -e "${GREEN}✅ No major accessibility issues found!${NC}"
else
    echo -e "${YELLOW}⚠️  Found $TOTAL_ISSUES potential accessibility issues${NC}"
    echo ""
    echo "Priority fixes:"
    echo "1. Add missing accessibilityLabel to buttons"
    echo "2. Add accessibilityHidden(true) to decorative images"
    echo "3. Verify Dynamic Type support in fonts"
    echo "4. Add accessibility hints for complex interactions"
fi
echo ""
echo "Run this check regularly: ./scripts/accessibility-check.sh"
