#!/bin/bash
# Basic Usage Example for iOS Localization Pipeline

# Setup configuration
export RESOURCES_PATH="MyApp/Resources"
export BASE_LANGUAGE="en"
export LANGUAGES="en,es,de,fr,ja"

echo "=== Localization Pipeline Demo ==="
echo ""

# 1. Analyze current state
echo "1. Analyzing current localization state..."
python3 localization_manager.py analyze

echo ""
echo "2. Checking translation completion..."
python3 check_translation_completion.py

echo ""
echo "3. Creating baseline for base-language change tracking..."
python3 track_english_changes.py --save-baseline

echo ""
echo "=== Setup Complete ==="
echo ""
echo "Next steps:"
echo "1. Edit ${BASE_LANGUAGE}.lproj/Localizable.strings to add new strings"
echo "2. Run: python3 track_english_changes.py --check --generate-tasks"
echo "3. Send translation_changes_*.json files to translators"
echo "4. Apply translations: python3 apply_translations_direct.py --all --input-dir ./translations"
echo "5. Update baseline: python3 track_english_changes.py --save-baseline"
