#!/usr/bin/env python3
"""
iOS Localization CI Check - Local Execution

This script replicates the CI pipeline checks locally for verification
before pushing changes. Use this to preview what CI will report.

USAGE:
    # Run all checks (full CI simulation)
    python3 localization_ci_check.py --all
    
    # Check for untranslated strings only (Edge Case 1)
    python3 localization_ci_check.py --untranslated
    
    # Check for English changes only (Edge Case 2)
    python3 localization_ci_check.py --english-changes
    
    # Generate translation tasks for English changes
    python3 localization_ci_check.py --english-changes --generate-tasks
    
    # Update baseline after translations complete
    python3 localization_ci_check.py --update-baseline

AGENT QUICK REFERENCE:
    Scenario: User modified English strings and wants to check impact
    Command:  python3 localization_ci_check.py --english-changes
    
    Scenario: Generate translation tasks for changed keys
    Command:  python3 localization_ci_check.py --english-changes --generate-tasks
    
    Scenario: Check if any translations are missing
    Command:  python3 localization_ci_check.py --untranslated
    
    Scenario: Full pre-push validation
    Command:  python3 localization_ci_check.py --all

OUTPUT:
    - Console report with findings
    - JSON files for any detected issues
    - Translation task files (if --generate-tasks used)

EXIT CODES:
    0 - Checks completed (may have warnings)
    1 - Error running checks
"""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Set, Tuple

# Configuration - can be overridden via environment variables
def get_resources_path() -> Path:
    env_path = os.environ.get('RESOURCES_PATH')
    if env_path:
        return Path(env_path)
    return Path('Resources')

RESOURCES_PATH = get_resources_path()
LANGUAGES = os.environ.get('LANGUAGES', 'es,de,fr,ja,pt-BR,it,ko,zh-Hans,zh-Hant,ru,ar,hi').split(',')
BASE_LANGUAGE = os.environ.get('BASE_LANGUAGE', 'en')
BASELINE_FILE = ".localization_baseline.json"

# Default exempt values - format specifiers, symbols, emojis
DEFAULT_EXEMPT = [
    '%@', '%@ %@', '%@, %@', '%@°', '%@°E', '%@°N', '%@°S', '%@°W',
    '•', '℞', '☉', '☽', '☾', '☿', '♀', '♂', '♃', '♄', '♅', '♆', '♇',
    '✨', '⭐', '🌅', '🌌', '🌕', '🌙', '🌟', '📍', '🔔', '🔭', '🔮', '🚀', '🧭',
    '⏰', '☀️', '🚀 %@', 'km', 'UTC', 'GMT', 'PRO',
]

# Load additional exempt values from environment variable
ADDITIONAL_EXEMPT = os.environ.get('EXEMPT_VALUES', '').split(',') if os.environ.get('EXEMPT_VALUES') else []
EXEMPT_VALUES = set(DEFAULT_EXEMPT + [v.strip() for v in ADDITIONAL_EXEMPT if v.strip()])


def parse_strings(filepath: Path) -> Dict[str, str]:
    """Parse a .strings file into a dictionary."""
    if not filepath.exists():
        return {}
    content = filepath.read_text(encoding='utf-8')
    pattern = r'"([^"]+)"\s*=\s*"(.*?)";'
    return {k: v for k, v in re.findall(pattern, content, re.DOTALL)}


def should_skip(key: str, value: str) -> bool:
    """Determine if a key/value should be skipped (format strings, symbols, etc.)."""
    if key in EXEMPT_VALUES or value in EXEMPT_VALUES:
        return True
    if value.startswith('%') and len(value) < 10:
        return True
    if '{' in value and len(value) < 30:
        return True
    if len(value) <= 2:
        return True
    return False


def check_untranslated_content() -> Tuple[List[Dict], bool]:
    """
    Check for base-language values in localized files (Edge Case 1).
    
    Returns:
        Tuple of (list of suspicious keys, has_findings)
    """
    print("=" * 70)
    print("CHECK 1: Untranslated Content Detection")
    print("=" * 70)
    print()
    
    en_path = RESOURCES_PATH / f"{BASE_LANGUAGE}.lproj" / "Localizable.strings"
    en_strings = parse_strings(en_path)
    
    if not en_strings:
        print(f"❌ Could not load base language strings file ({BASE_LANGUAGE})")
        return [], False
    
    print(f"Loaded {len(en_strings)} keys from base language ({BASE_LANGUAGE})")
    print()
    
    suspicious_keys = []
    
    for lang in LANGUAGES:
        lang_path = RESOURCES_PATH / f"{lang}.lproj" / "Localizable.strings"
        lang_strings = parse_strings(lang_path)
        
        for key, en_value in en_strings.items():
            if should_skip(key, en_value):
                continue
            
            if key in lang_strings and lang_strings[key] == en_value:
                suspicious_keys.append({
                    'language': lang,
                    'key': key,
                    'english_value': en_value
                })
    
    if suspicious_keys:
        # Group by language
        by_lang = {}
        for item in suspicious_keys:
            by_lang.setdefault(item['language'], []).append(item)
        
        print(f"⚠️  Found {len(suspicious_keys)} keys with base-language values in localized files:")
        print()
        
        for lang, items in sorted(by_lang.items()):
            print(f"  {lang}: {len(items)} keys")
            for item in items[:3]:
                preview = item['english_value'][:60]
                if len(item['english_value']) > 60:
                    preview += "..."
                print(f"    - {item['key']}: \"{preview}\"")
            if len(items) > 3:
                print(f"    ... and {len(items) - 3} more")
            print()
        
        # Write report
        report_path = Path("suspicious_english_values.json")
        report_path.write_text(json.dumps(suspicious_keys, indent=2))
        print(f"📄 Full report written to: {report_path}")
        print()
        print("💡 These may be:")
        print("   - Intentionally untranslated (format strings, technical terms)")
        print("   - Missing translations that need to be filled in")
        print()
        
        return suspicious_keys, True
    else:
        print("✅ No suspicious base-language values found in localized files")
        print()
        return [], False


def check_english_changes(generate_tasks: bool = False) -> Tuple[bool, bool]:
    """
    Check for English string changes since baseline (Edge Case 2).
    
    Args:
        generate_tasks: If True, generate translation task files
        
    Returns:
        Tuple of (has_changes, success)
    """
    print("=" * 70)
    print("CHECK 2: English String Change Detection")
    print("=" * 70)
    print()
    
    baseline_path = Path(BASELINE_FILE)
    if not baseline_path.exists():
        print(f"❌ Baseline file not found: {BASELINE_FILE}")
        print()
        print("To create a baseline, run:")
        print("  python3 track_english_changes.py --save-baseline")
        print()
        return False, False
    
    # Run the track_english_changes.py script
    cmd = ["python3", "track_english_changes.py", "--check"]
    if generate_tasks:
        cmd.append("--generate-tasks")
    
    result = subprocess.run(cmd, capture_output=True, text=True)
    
    print(result.stdout)
    if result.stderr:
        print(result.stderr)
    
    # Check if translation task files were generated
    task_files = list(Path(".").glob("translation_changes_*.json"))
    has_changes = len(task_files) > 0
    
    if has_changes:
        print(f"📄 Generated {len(task_files)} translation task files:")
        for f in task_files:
            print(f"   - {f}")
        print()
        
        if not generate_tasks:
            print("💡 To generate translation tasks, run:")
            print("  python3 localization_ci_check.py --english-changes --generate-tasks")
            print()
    
    return has_changes, result.returncode == 0


def update_baseline() -> bool:
    """Update the localization baseline."""
    print("=" * 70)
    print("UPDATING LOCALIZATION BASELINE")
    print("=" * 70)
    print()
    
    result = subprocess.run(
        ["python3", "track_english_changes.py", "--save-baseline"],
        capture_output=True,
        text=True
    )
    
    print(result.stdout)
    if result.stderr:
        print(result.stderr)
    
    if result.returncode == 0:
        print()
        print("✅ Baseline updated successfully")
        print()
        print("Next steps:")
        print("  1. Review the changes: git diff .localization_baseline.json")
        print("  2. Commit the updated baseline:")
        print("     git add .localization_baseline.json")
        print("     git commit -m 'chore(localization): update baseline'")
        return True
    else:
        print()
        print("❌ Failed to update baseline")
        return False


def main():
    parser = argparse.ArgumentParser(
        description='Run localization CI checks locally',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
EXAMPLES:
    # Run all checks (full CI simulation)
    python3 %(prog)s --all
    
    # Check for untranslated strings only
    python3 %(prog)s --untranslated
    
    # Check for English changes
    python3 %(prog)s --english-changes
    
    # Generate translation tasks for English changes
    python3 %(prog)s --english-changes --generate-tasks
    
    # Update baseline after translations complete
    python3 %(prog)s --update-baseline
        """
    )
    
    parser.add_argument(
        '--all', '-a',
        action='store_true',
        help='Run all checks (full CI simulation)'
    )
    parser.add_argument(
        '--untranslated', '-u',
        action='store_true',
        help='Check for untranslated content (Edge Case 1)'
    )
    parser.add_argument(
        '--english-changes', '-e',
        action='store_true',
        help='Check for English string changes (Edge Case 2)'
    )
    parser.add_argument(
        '--generate-tasks', '-g',
        action='store_true',
        help='Generate translation task files (use with --english-changes)'
    )
    parser.add_argument(
        '--update-baseline', '-b',
        action='store_true',
        help='Update the localization baseline'
    )
    
    args = parser.parse_args()
    
    # If no arguments, show help
    if not any([args.all, args.untranslated, args.english_changes, args.update_baseline]):
        parser.print_help()
        return 0
    
    print()
    print("🌍 iOS Localization CI Check")
    print("=" * 70)
    print()
    
    exit_code = 0
    
    # Update baseline
    if args.update_baseline:
        if not update_baseline():
            exit_code = 1
        return exit_code
    
    # Run checks
    has_findings = False
    
    if args.all or args.untranslated:
        _, found = check_untranslated_content()
        has_findings = has_findings or found
    
    if args.all or args.english_changes:
        changed, success = check_english_changes(args.generate_tasks)
        has_findings = has_findings or changed
        if not success:
            exit_code = 1
    
    # Summary
    print("=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print()
    
    if has_findings:
        print("⚠️  Findings detected - review the output above")
        print()
        print("Next steps:")
        if args.english_changes or args.all:
            print("  - If English changes are intentional, translations may be needed")
            print("  - Translation task files have been generated (see artifacts above)")
        if args.untranslated or args.all:
            print("  - Review suspicious_english_values.json for potential issues")
    else:
        print("✅ No issues detected")
    
    print()
    
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
