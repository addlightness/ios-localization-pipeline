# AGENTS

## Skills

- `ios-localization-pipeline`: Localization CI/CD pipeline for iOS apps
- `ios-accessibility-check`: Accessibility compliance checking for iOS apps

---

## ios-localization-pipeline

### Overview

This skill covers the automated CI/CD pipeline for iOS localization quality assurance. The pipeline runs on every PR that touches localization files and provides non-blocking reports on:

1. **Untranslated Content Detection**: Keys that exist in non-English files but still have English values
2. **English Change Detection**: When English strings change (requiring retranslation in other languages)
3. **Translation Task Generation**: Automated generation of task files for translators

### Workflow File

**Location**: `.github/workflows/localization.yml`

**Configuration via environment variables**:
- `RESOURCES_PATH`: Path to .lproj directories (default: `Resources`)
- `LANGUAGES`: Comma-separated list of language codes
- `BASE_LANGUAGE`: Source language code (default: `en`)
- `EXEMPT_VALUES`: Additional values to exclude from checks

### Quick Reference for Agents

```bash
# Check for untranslated strings (English values in non-English files)
python3 check_translation_completion.py --show-missing --limit 20

# Detect English changes since baseline
python3 track_english_changes.py --check

# Generate translation tasks for changed keys
python3 track_english_changes.py --check --generate-tasks

# Update baseline after intentional English changes (MUST DO after shipping English)
python3 track_english_changes.py --save-baseline
```

### Edge Case Detection Details

#### Edge Case 1: Keys Exist with English Values

**Detection**: `check_translation_completion.py` + custom logic in CI

**Default Exclusions** (values expected to match English):
- Format specifiers: `%@`, `%1$@`, `%d`, `%.1f`
- Placeholders: `{exact}`, `{time}`, `{city}`, etc.
- Symbols: `☉`, `☽`, `♃`, `♄`, etc.
- Emojis: `✨`, `⭐`, `🌅`, etc.
- Technical terms: `UTC`, `GMT`, `km`, `PRO`
- Prices: `$111.99`, `$7.99`, etc.
- Single characters

**Customization**: Add to `EXEMPT_VALUES` env var (comma-separated)

**CI Behavior**: Reports as warning, does NOT block merge

#### Edge Case 2: English Changed but Key Same

**Detection**: `track_english_changes.py` compares MD5 hashes of English values against `.localization_baseline.json`

**CI Behavior**:
1. Detects changes between PR branch and base branch baseline
2. Generates `translation_changes_{lang}.json` files for all languages
3. Uploads as artifacts for localization team
4. Posts PR comment with summary

### Baseline Management

**What is the baseline?**
`.localization_baseline.json` stores MD5 hashes of all English strings. It tracks the state of English copy at the time translations were last synchronized.

**When to update:**
- After intentional English copy changes are merged
- After translations are completed for changed keys
- When starting a new localization sprint

**How to update:**
```bash
python3 track_english_changes.py --save-baseline
git add .localization_baseline.json
git commit -m "chore(localization): update baseline for [reason]"
```

**⚠️ IMPORTANT**: Do NOT update the baseline until translations are actually complete.

### Translation Task File Format

Generated files (`translation_changes_{lang}.json`) follow this structure:

```json
{
  "generated_at": "2026-02-09T18:30:00",
  "language": "de",
  "total_tasks": 5,
  "changed_count": 3,
  "new_count": 2,
  "tasks": [
    {
      "key": "welcome.title",
      "en": "Welcome to MyApp",
      "current_translation": "Willkommen bei MyApp",
      "status": "changed"
    }
  ]
}
```

### Common Scenarios

#### Scenario: PR Modifies English Strings

**Agent actions**:
1. Check what changed: `python3 track_english_changes.py --check`
2. If changes are intentional, generate tasks: `python3 track_english_changes.py --check --generate-tasks`
3. Inform user that translation task files have been generated
4. Remind user to update baseline AFTER translations are done

#### Scenario: CI Reports Suspicious English Values

**Agent actions**:
1. Review the reported keys: `python3 check_translation_completion.py --show-missing`
2. Check if they are false positives (format strings, technical terms)
3. If legitimate untranslated strings, inform user which languages need attention

#### Scenario: Preparing for Localization Sprint

**Agent actions**:
1. Ensure baseline is current: `python3 track_english_changes.py --save-baseline`
2. Run full analysis: `python3 localization_manager.py analyze`
3. Export to CSV if needed: `python3 localization_manager.py export`

### Troubleshooting

**Issue**: CI reports "No baseline found"
- **Solution**: Run `python3 track_english_changes.py --save-baseline` and commit the file

**Issue**: False positives for untranslated strings
- **Solution**: Add the value to the `EXEMPT_VALUES` environment variable

**Issue**: Translation tasks not generated
- **Solution**: Ensure `.localization_baseline.json` is committed and up to date

---

## ios-hardcoded-string-detection

### Overview

This skill covers the detection of hardcoded strings in Swift source files that should be localized. Unlike the localization CI which tracks translation completeness, this check focuses on **preventing hardcoded English strings from being introduced** in the codebase.

### Why This Matters

Hardcoded strings bypass the localization system entirely, causing:
- **Inconsistent UX**: Non-English users see English text
- **Accessibility issues**: Screen readers can't access proper localization keys
- **Maintenance burden**: Finding and fixing these retroactively is time-consuming

### Detection Script

**Location**: `scripts/check_localization.py`

**What it catches**:
1. `Text("...")` - SwiftUI Text views with hardcoded strings
2. `label: "..."` - Common in DetailRow and other components
3. `Button(action: ...) { "..." }` - Button labels
4. `return "..."` - Computed properties returning hardcoded text
5. Array/dictionary literals containing user-facing text

**Example violations**:
```swift
// ❌ BAD - Hardcoded string
Text("Welcome to the app")
label: "Best Time"
return "Naked Eye"

// ✅ GOOD - Localized
Text(NSLocalizedString("welcome.title", comment: ""))
label: NSLocalizedString("observation.best_time", comment: "")
return NSLocalizedString("equipment.naked_eye", comment: "")
```

### Usage

**Manual check**:
```bash
# Check entire project
python3 scripts/check_localization.py --path YourApp/

# Check specific file
python3 scripts/check_localization.py --path YourApp/Views/MyView.swift

# Strict mode (treat warnings as errors)
python3 scripts/check_localization.py --path YourApp/ --strict

# JSON output for CI
python3 scripts/check_localization.py --path YourApp/ --json
```

**Pre-commit hook**:
```bash
# Install hook
bash scripts/install-precommit.sh

# The hook will run automatically on git commit
# To bypass (emergency only): git commit --no-verify
```

### CI Integration

**Workflow**: `.github/workflows/localization-check.yml`

**Configuration via environment variable**:
- `SOURCE_PATH`: Path to Swift source files (default: `.`)

**Behavior**:
1. Runs `--strict` check on all Swift files
2. If errors found, posts PR comment with file/line details
3. Uploads JSON report as artifact
4. **FAILS the build** if hardcoded strings detected

### Fixing Violations

When the script finds hardcoded strings:

1. **Add the translation key** to all `.lproj/Localizable.strings` files
2. **Update the code** to use `NSLocalizedString()`:
   ```swift
   // Before
   Text("I Saw It!")
   
   // After
   Text(NSLocalizedString("observation.i_saw_it", comment: "I saw it button"))
   ```
3. **Re-run the check** to verify fix

### Whitelist

Some strings don't need localization and are whitelisted:
- Format specifiers: `%@`, `%d`, `%.1f`
- Hex colors: `#FFFFFF`
- Time/date formats: `12:30 PM`, `01/15/2026`
- camelCase identifiers: `systemImage`, `backgroundColor`
- Debug strings: `debugSomething`, `FIXME`

To add a new pattern to the whitelist, edit `scripts/check_localization.py`:
```python
WHITELIST = [
    r'^\s*$',  # Empty string
    r'^[%0-9\s\.\-_]+$',  # Format specifiers only
    # Add your pattern here
]
```

### Troubleshooting

**Issue**: Script reports false positives for technical identifiers
- **Solution**: Add pattern to `WHITELIST` in the script

**Issue**: "NSLocalizedString not found" errors in CI
- **Solution**: Ensure all keys exist in `en.lproj/Localizable.strings`

**Issue**: Too many violations to fix at once
- **Solution**: Fix incrementally, add `// localization:ignore` comment for known issues
