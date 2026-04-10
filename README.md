# iOS Localization & Accessibility Pipeline

A comprehensive, reusable CI/CD pipeline and toolkit for iOS localization management and accessibility compliance checking.

## Features

### Localization Management
- ✅ **Translation Completion Analysis** - Check which keys are missing or untranslated
- **English Change Detection** - Detect when English strings change (requiring retranslation)
- **Translation Task Generation** - Auto-generate task files for translators
- **CSV Export/Import** - Easy spreadsheet workflows for translations
- **Automatic Backups** - Timestamped backups before any changes
- **Baseline Management** - Track English string changes over time
- **Configurable Base Language** - Use `BASE_LANGUAGE` instead of assuming `en`

### Accessibility Checking
- **Hardcoded String Detection** - Find strings that should be localized
- **Accessibility Label Verification** - Check for missing accessibility labels
- **Dynamic Type Support** - Verify fonts support accessibility sizing
- **CI Integration** - Automated checks on every PR

### App Store Connect Metadata
- **App Metadata Localization** - Audit/apply app info and version localization payloads
- **Subscription Localization** - Audit/apply auto-renewable subscription localizations
- **Locked-State Handling** - Continue when ASC blocks edits on already-active records

## Quick Start

### 1. Setup

Clone or copy this repository into your project:

```bash
git clone https://github.com/yourusername/ios-localization-pipeline.git
# Or copy the files into your existing project
```

### 2. Configure Your Paths

Set environment variables or use command-line arguments:

```bash
# Option 1: Environment variables (recommended for CI)
export RESOURCES_PATH="YourApp/Resources"
export LANGUAGES="es,de,fr,ja,pt-BR,it,ko,zh-Hans,zh-Hant,ru,ar,hi"
export BASE_LANGUAGE="en"

# Option 2: Command-line arguments
python3 localization_manager.py analyze --resources-path "YourApp/Resources"
```

### 3. Run Initial Analysis

```bash
# Check current localization status
python3 localization_manager.py analyze

# Check true translation completion (excludes format strings)
python3 check_translation_completion.py --show-missing

# Scan for hardcoded strings
python3 scripts/check_localization.py --path YourApp/ --strict
```

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `RESOURCES_PATH` | Path to your .lproj directories | `Resources` |
| `LANGUAGES` | Comma-separated list of language codes | `es,de,fr,ja,pt-BR,it,ko,zh-Hans,zh-Hant,ru,ar,hi` |
| `BASE_LANGUAGE` | Source language code | `en` |
| `LOCALIZATION_BACKUP_DIR` | Backup directory for `localization_manager.py` | `localization_backups` |
| `EXEMPT_VALUES` | Additional values to exclude from translation checks | (empty) |
| `ASC_ISSUER_ID` | App Store Connect issuer ID | (empty) |
| `ASC_KEY_ID` | App Store Connect key ID | (empty) |
| `ASC_PRIVATE_KEY_PATH` | Path to App Store Connect `.p8` key | (empty) |

### GitHub Actions Configuration

Set these as repository variables (Settings > Secrets and variables > Actions > Variables):

- `RESOURCES_PATH` - Path to your Resources directory
- `LANGUAGES` - Comma-separated language codes
- `SOURCE_PATH` - Path to Swift source files (for hardcoded string checks)

## Usage

### Localization Management

```bash
# Create timestamped backup
python3 localization_manager.py backup

# Analyze localization status (missing keys, untranslated strings)
python3 localization_manager.py analyze

# Export to CSV for translation
python3 localization_manager.py export

# Import translations from CSV
python3 localization_manager.py import localization_export_20260103_120000.csv

# Remove duplicates and sort alphabetically
python3 localization_manager.py cleanup
```

### Track English Changes

```bash
# Save baseline before modifying English
python3 track_english_changes.py --save-baseline

# After modifying English, check what changed
python3 track_english_changes.py --check

# Generate translation tasks for changed keys
python3 track_english_changes.py --check --generate-tasks
```

### Check Translation Completion

```bash
# Check all languages
python3 check_translation_completion.py

# Check specific language
python3 check_translation_completion.py --lang de

# Show untranslated keys
python3 check_translation_completion.py --show-missing --limit 20
```

### Apply Translations

```bash
# Apply from JSON file
python3 apply_translations_direct.py --lang de --input translations_de.json

# Apply all languages in directory
python3 apply_translations_direct.py --all --input-dir ./translations
```

### Hardcoded String Detection

```bash
# Check Swift files for hardcoded strings
python3 scripts/check_localization.py --path YourApp/

# Strict mode (more sensitive)
python3 scripts/check_localization.py --path YourApp/ --strict

# JSON output for CI
python3 scripts/check_localization.py --path YourApp/ --json
```

### Accessibility Check

```bash
# Run accessibility checks
bash scripts/accessibility-check.sh
```

### App Store Connect Metadata

```bash
# Install ASC script dependencies
pip install -r Buildout/requirements.txt

# Audit app metadata localizations
python3 Buildout/asc_metadata_localize.py \
  --bundle-id com.example.app \
  --locales en-US,de-DE,fr-FR \
  --overrides Buildout/asc_metadata_overrides.example.json

# Apply only missing metadata locales
python3 Buildout/asc_metadata_localize.py \
  --bundle-id com.example.app \
  --locales de-DE,fr-FR \
  --overrides Buildout/asc_metadata_overrides.example.json \
  --create-missing-only \
  --apply

# Audit subscription localizations
python3 Buildout/asc_subscription_localize.py \
  --bundle-id com.example.app \
  --products com.example.app.pro.monthly \
  --localizations Buildout/subscription_localizations.example.json \
  --dry-run

# Apply subscription localizations
python3 Buildout/asc_subscription_localize.py \
  --bundle-id com.example.app \
  --products com.example.app.pro.monthly \
  --localizations Buildout/subscription_localizations.example.json
```

Notes:
- `Buildout/asc_metadata_localize.py` requires an editable App Store version for `version_localizations`. If none exists, it lists the current version states and tells you what to create.
- `--create-missing-only` is useful when existing default locales are locked in App Store Connect and you only want to add new locales.
- Use `--fail-on-locked` if you want locked ASC records to fail the run instead of being reported as warnings.

## GitHub Actions Integration

The pipeline includes two workflows:

### 1. Localization Audit (`localization.yml`)

Runs on PRs that modify `.strings` files:
- Detects untranslated content (English values in non-English files)
- Detects English string changes
- Generates translation task artifacts
- Posts PR comments with findings

### 2. Localization Compliance Check (`localization-check.yml`)

Runs on PRs that modify Swift files:
- Detects hardcoded strings that should be localized
- Fails the build if violations found
- Comments on PR with violations

### Required Permissions

Add these permissions to your workflow or repository:

```yaml
permissions:
  contents: read
  pull-requests: write
  issues: write
```

## Project Structure

```
.
├── .github/workflows/
│   ├── localization.yml          # Main localization CI workflow
│   └── localization-check.yml    # Hardcoded string detection
├── Buildout/
│   ├── asc_common.py             # Shared ASC API client/error helpers
│   ├── asc_metadata_localize.py  # App metadata localization audit/apply
│   ├── asc_subscription_localize.py  # Subscription localization audit/apply
│   ├── asc_metadata_overrides.example.json
│   ├── subscription_localizations.example.json
│   └── requirements.txt          # ASC script dependencies
├── scripts/
│   ├── check_localization.py     # Hardcoded string scanner
│   ├── accessibility-check.sh    # Accessibility audit script
│   └── install-precommit.sh      # Pre-commit hook installer
├── localization_manager.py       # Main localization management tool
├── track_english_changes.py      # English change detection
├── check_translation_completion.py  # Translation completion check
├── apply_translations_direct.py  # Direct .strings file updater
├── mark_for_retranslation.py     # Mark keys for retranslation
├── localization_ci_check.py      # Local CI simulation
├── .localization_baseline.json   # English string baseline (auto-generated)
└── localization_backups/         # Timestamped backups (auto-generated)
```

## Expected Directory Structure

Your project should have this structure:

```
YourApp/
├── Resources/
│   ├── <base>.lproj/
│   │   └── Localizable.strings
│   ├── de.lproj/
│   │   └── Localizable.strings
│   ├── fr.lproj/
│   │   └── Localizable.strings
│   └── ... (other languages)
└── ... (source files)
```

## Translation Workflow Example

### 1. Initial Setup

```bash
# Save baseline
python3 track_english_changes.py --save-baseline
```

### 2. Add New English Strings

Edit `<BASE_LANGUAGE>.lproj/Localizable.strings` to add new keys.

### 3. Detect Changes

```bash
# See what changed
python3 track_english_changes.py --check

# Generate tasks for translators
python3 track_english_changes.py --check --generate-tasks
```

### 4. Translate

Send the generated `translation_changes_*.json` files to translators.

### 5. Apply Translations

After receiving translations:

```bash
# Place translation files in directory
python3 apply_translations_direct.py --all --input-dir ./translations
```

### 6. Verify

```bash
# Check completion
python3 check_translation_completion.py

# Cleanup and sort
python3 localization_manager.py cleanup
```

### 7. Update Baseline

```bash
# After all translations are complete
python3 track_english_changes.py --save-baseline
git add .localization_baseline.json
git commit -m "chore(localization): update baseline"
```

## Pre-Commit Hook

Install the pre-commit hook to catch hardcoded strings before committing:

```bash
bash scripts/install-precommit.sh
```

## Exempt Values

Some values don't need translation (format specifiers, symbols, etc.). These are automatically excluded:

- Format specifiers: `%@`, `%d`, `%.1f`
- Symbols: `☉`, `☽`, `♃`, etc.
- Emojis: `✨`, `⭐`, etc.
- Technical terms: `UTC`, `GMT`, `km`

Add custom exempt values:

```bash
export EXEMPT_VALUES="CustomTerm,BrandName,APIKey"
```

## Troubleshooting

### No baseline found

```bash
python3 track_english_changes.py --save-baseline
```

### Import not applying all translations

Use direct application instead:
```bash
python3 apply_translations_direct.py --lang de --input translations.json
```

### False positives in hardcoded string detection

Add patterns to the whitelist in `scripts/check_localization.py`:

```python
WHITELIST = [
    r'^YourPattern$',  # Add your pattern
    # ... existing patterns
]
```

## Language Support

Default supported languages:
- `en` - English (base)
- `es` - Spanish
- `de` - German
- `fr` - French
- `ja` - Japanese
- `pt-BR` - Portuguese (Brazil)
- `it` - Italian
- `ko` - Korean
- `zh-Hans` - Chinese (Simplified)
- `zh-Hant` - Chinese (Traditional)
- `ru` - Russian
- `ar` - Arabic
- `hi` - Hindi

Customize via the `LANGUAGES` environment variable.

## Contributing

Contributions are welcome! Please ensure:
- Scripts remain app-agnostic
- Configuration is via environment variables or CLI args
- Documentation is updated for any new features

## License

MIT License - See LICENSE file for details
