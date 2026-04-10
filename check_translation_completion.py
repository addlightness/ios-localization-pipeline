#!/usr/bin/env python3
"""
Check true translation completion status, excluding format strings and technical terms.

The standard analyzer counts any value equal to English as "untranslated", but this
includes format strings (%@, {placeholder}), symbols (☉, ♃), emojis, and technical
terms (UTC, km) that should remain the same across languages.

This script provides a more accurate completion percentage by excluding these.

Usage:
    python3 check_translation_completion.py
    python3 check_translation_completion.py --lang de
    python3 check_translation_completion.py --show-missing
"""

import argparse
import os
import re
from typing import Dict, List, Set, Tuple

BASE_LANGUAGE = os.environ.get('BASE_LANGUAGE', 'en')
DEFAULT_LANGUAGES = 'de,fr,es,it,ja,ko,pt-BR,zh-Hans,zh-Hant,ru,ar,hi'


# Keys and values that should remain the same across languages
# These are format specifiers, symbols, emojis, and technical terms
DEFAULT_EXEMPT = [
    '%@', '%@ %@', '%@, %@', '%@°', '%@°E', '%@°N', '%@°S', '%@°W',
    '•', '℞', '☉', '☽', '☾', '☿', '♀', '♂', '♃', '♄', '♅', '♆', '♇',
    '✨', '⭐', '🌅', '🌌', '🌕', '🌙', '🌟', '📍', '🔔', '🔭', '🔮', '🚀', '🧭',
    '⏰', '☀️', '🚀 %@', 'km', 'UTC', 'GMT', 'PRO',
]

# Load additional exempt values from environment variable
ADDITIONAL_EXEMPT = os.environ.get('EXEMPT_VALUES', '').split(',') if os.environ.get('EXEMPT_VALUES') else []
KEYS_TO_SKIP: Set[str] = set(DEFAULT_EXEMPT + [v.strip() for v in ADDITIONAL_EXEMPT if v.strip()])


def parse_strings_file(filepath: str) -> Dict[str, str]:
    """Parse a .strings file and return a dict of key-value pairs."""
    translations = {}
    if not os.path.exists(filepath):
        return translations
    
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    pattern = r'"([^"]+)"\s*=\s*"(.*?)";'
    matches = re.findall(pattern, content, re.DOTALL)
    
    for key, value in matches:
        translations[key] = value
    
    return translations


def should_skip(key: str, en_value: str) -> bool:
    """Determine if a key/value should be skipped (format strings, symbols, etc.)."""
    if key in KEYS_TO_SKIP or en_value in KEYS_TO_SKIP:
        return True
    
    # Skip format specifiers
    if en_value.startswith('%') and len(en_value) < 10:
        return True
    
    # Skip placeholder strings
    if '{' in en_value and len(en_value) < 30:
        return True
    
    # Skip single characters (symbols)
    if len(en_value) <= 2:
        return True
    
    return False


def check_language(lang: str, en_trans: Dict[str, str], resources_path: str) -> Tuple[int, int, List[str]]:
    """
    Check translation completion for a single language.
    
    Returns:
        Tuple of (translated_count, total_to_translate, missing_keys)
    """
    lang_path = os.path.join(resources_path, f"{lang}.lproj", "Localizable.strings")
    lang_trans = parse_strings_file(lang_path)
    
    total_to_translate = 0
    translated = 0
    missing = []
    
    for key, en_val in en_trans.items():
        if should_skip(key, en_val):
            continue
        
        total_to_translate += 1
        lang_val = lang_trans.get(key, '')
        
        if lang_val and lang_val != en_val:
            translated += 1
        else:
            missing.append(key)
    
    return translated, total_to_translate, missing


def main():
    parser = argparse.ArgumentParser(
        description='Check true translation completion status.'
    )
    parser.add_argument(
        '--lang', '-l',
        help='Check specific language only'
    )
    parser.add_argument(
        '--resources-path', '-r',
        default=os.environ.get('RESOURCES_PATH', 'Resources'),
        help='Path to Resources directory (default: Resources, or from RESOURCES_PATH env var)'
    )
    parser.add_argument(
        '--show-missing', '-m',
        action='store_true',
        help='Show list of untranslated keys'
    )
    parser.add_argument(
        '--limit', '-n',
        type=int,
        default=10,
        help='Limit number of missing keys shown (default: 10)'
    )
    
    args = parser.parse_args()
    
    # Load base translations
    base_path = os.path.join(args.resources_path, f'{BASE_LANGUAGE}.lproj', 'Localizable.strings')
    if not os.path.exists(base_path):
        print(f"❌ Base language file not found: {base_path}")
        return
    
    en_trans = parse_strings_file(base_path)
    print(f"Base language ({BASE_LANGUAGE}) has {len(en_trans)} keys\n")
    
    # Determine which languages to check
    if args.lang:
        languages = [args.lang]
    else:
        # Get languages from env var or use defaults
        languages = os.environ.get('LANGUAGES', DEFAULT_LANGUAGES).split(',')
        languages = [l.strip() for l in languages if l.strip() != BASE_LANGUAGE]
    
    # Check each language
    print("=" * 70)
    print("TRUE TRANSLATION COMPLETION STATUS")
    print("=" * 70)
    print()
    print(f"{'Language':<15} {'Translated':>10} {'Total':>8} {'Complete':>10}")
    print("-" * 70)
    
    results = []
    for lang in languages:
        translated, total, missing = check_language(lang, en_trans, args.resources_path)
        completion = (translated / total * 100) if total > 0 else 100
        results.append((lang, translated, total, completion, missing))
        print(f"{lang:<15} {translated:>10} {total:>8} {completion:>9.1f}%")
    
    print("-" * 70)
    print()
    
    # Show missing keys if requested
    if args.show_missing:
        for lang, translated, total, completion, missing in results:
            if missing:
                print(f"\n{lang} - {len(missing)} untranslated keys:")
                for key in missing[:args.limit]:
                    en_val = en_trans.get(key, '')
                    preview = en_val[:60] + '...' if len(en_val) > 60 else en_val
                    print(f"  - {key}")
                    print(f"    EN: {preview}")
                if len(missing) > args.limit:
                    print(f"  ... and {len(missing) - args.limit} more")
    
    print("=" * 70)
    print("Note: Format strings, symbols, emojis, and technical terms are excluded")
    print("=" * 70)


if __name__ == '__main__':
    main()
