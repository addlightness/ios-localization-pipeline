#!/bin/bash
# Install pre-commit hook for localization checks

HOOK_FILE=".git/hooks/pre-commit"

cat > "$HOOK_FILE" << 'EOF'
#!/bin/bash
# Pre-commit hook to check for hardcoded strings

echo "🔍 Checking for hardcoded strings in staged Swift files..."

# Get list of staged Swift files
STAGED_FILES=$(git diff --cached --name-only --diff-filter=ACMR | grep '\.swift$')

if [ -z "$STAGED_FILES" ]; then
    exit 0
fi

VIOLATIONS=0

for file in $STAGED_FILES; do
    # Skip test files
    if [[ "$file" == *"Test"* ]] || [[ "$file" == *"Mock"* ]]; then
        continue
    fi
    
    # Check for hardcoded strings
    if [ -f "$file" ]; then
        RESULT=$(python3 scripts/check_localization.py --path "$file" 2>&1)
        if echo "$RESULT" | grep -q "❌ FAIL"; then
            echo ""
            echo "⚠️  Hardcoded strings found in: $file"
            echo "$RESULT" | grep -A 5 "Hardcoded:"
            echo ""
            VIOLATIONS=$((VIOLATIONS + 1))
        fi
    fi
done

if [ $VIOLATIONS -gt 0 ]; then
    echo ""
    echo "❌ Found hardcoded strings that should be localized!"
    echo ""
    echo "Please fix by using:"
    echo '   NSLocalizedString("key", comment: "description")'
    echo ""
    echo "Or run with --no-verify to skip this check (not recommended)"
    echo ""
    exit 1
fi

echo "✅ No hardcoded strings found"
exit 0
EOF

chmod +x "$HOOK_FILE"

echo "✅ Pre-commit hook installed to $HOOK_FILE"
echo ""
echo "The hook will check staged Swift files for hardcoded strings before each commit."
echo ""
echo "To bypass in emergencies: git commit --no-verify"
