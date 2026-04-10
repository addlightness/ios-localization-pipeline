#!/usr/bin/env python3
"""
Track changes to base-language strings that require re-translation in other languages.

When base-language copy changes (but keys stay the same), this tool detects which
translations are now outdated and need updating.

Usage:
    # Create baseline of current base-language strings
    python3 track_english_changes.py --save-baseline
    
    # After modifying base-language strings, check what changed
    python3 track_english_changes.py --check
    
    # Check and generate translation tasks for changed keys only
    python3 track_english_changes.py --check --generate-tasks
    
    # Compare specific keys
    python3 track_english_changes.py --check --filter "onboarding."
"""

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Set, Tuple

BASELINE_FILE = ".localization_baseline.json"
BASE_LANGUAGE = os.environ.get('BASE_LANGUAGE', 'en')
DEFAULT_LANGUAGES = 'de,fr,es,it,ja,ko,pt-BR,zh-Hans,zh-Hant,ru,ar,hi'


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


def compute_hash(value: str) -> str:
    """Compute a hash of the string value for comparison."""
    return hashlib.md5(value.encode('utf-8')).hexdigest()[:16]


def save_baseline(resources_path: str) -> Dict[str, str]:
    """Save current base-language strings as baseline."""
    base_path = os.path.join(resources_path, f'{BASE_LANGUAGE}.lproj', 'Localizable.strings')
    en_trans = parse_strings_file(base_path)
    
    baseline = {
        'timestamp': datetime.now().isoformat(),
        'key_count': len(en_trans),
        'strings': {key: {'value': value, 'hash': compute_hash(value)} 
                   for key, value in en_trans.items()}
    }
    
    with open(BASELINE_FILE, 'w', encoding='utf-8') as f:
        json.dump(baseline, f, indent=2, ensure_ascii=False)
    
    print(f"✅ Baseline saved: {len(en_trans)} keys")
    print(f"   File: {BASELINE_FILE}")
    return baseline


def load_baseline() -> Dict:
    """Load the saved baseline."""
    if not os.path.exists(BASELINE_FILE):
        print(f"❌ No baseline found. Run with --save-baseline first.")
        sys.exit(1)
    
    with open(BASELINE_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)


def check_changes(resources_path: str, filter_pattern: str = None) -> List[Tuple[str, str, str]]:
    """
    Check which base-language strings have changed since baseline.
    
    Returns:
        List of (key, old_value, new_value) tuples
    """
    baseline = load_baseline()
    
    base_path = os.path.join(resources_path, f'{BASE_LANGUAGE}.lproj', 'Localizable.strings')
    current_en = parse_strings_file(base_path)
    
    changes = []
    new_keys = []
    removed_keys = []
    
    # Check for changed and removed keys
    for key, baseline_data in baseline['strings'].items():
        if key not in current_en:
            removed_keys.append(key)
            continue
        
        current_value = current_en[key]
        current_hash = compute_hash(current_value)
        
        if current_hash != baseline_data['hash']:
            changes.append((key, baseline_data['value'], current_value))
    
    # Check for new keys
    for key in current_en:
        if key not in baseline['strings']:
            new_keys.append(key)
    
    # Apply filter if provided
    if filter_pattern:
        changes = [(k, o, n) for k, o, n in changes if filter_pattern in k]
        new_keys = [k for k in new_keys if filter_pattern in k]
        removed_keys = [k for k in removed_keys if filter_pattern in k]
    
    return changes, new_keys, removed_keys


def generate_translation_tasks(changes: List[Tuple[str, str, str]], 
                                new_keys: List[str],
                                resources_path: str) -> Dict[str, List[Dict]]:
    """
    Generate translation tasks for changed and new keys.
    
    Returns dict of language -> list of translation tasks
    """
    base_path = os.path.join(resources_path, f'{BASE_LANGUAGE}.lproj', 'Localizable.strings')
    current_en = parse_strings_file(base_path)
    
    languages = os.environ.get('LANGUAGES', DEFAULT_LANGUAGES).split(',')
    languages = [l.strip() for l in languages if l.strip() and l.strip() != BASE_LANGUAGE]
    
    tasks = {}
    
    # Combine changed and new keys
    all_keys_to_translate = [key for key, _, _ in changes] + new_keys
    
    for lang in languages:
        lang_path = os.path.join(resources_path, f'{lang}.lproj', 'Localizable.strings')
        lang_trans = parse_strings_file(lang_path)
        
        task_list = []
        
        for key in all_keys_to_translate:
            if key not in current_en:
                continue
            
            task_list.append({
                'key': key,
                'en': current_en[key],
                'current_translation': lang_trans.get(key, ''),
                'status': 'changed' if key in [c[0] for c in changes] else 'new'
            })
        
        if task_list:
            tasks[lang] = task_list
    
    return tasks


def main():
    parser = argparse.ArgumentParser(
        description='Track changes to base-language strings that require re-translation.'
    )
    parser.add_argument(
        '--save-baseline', '-s',
        action='store_true',
        help='Save current base-language strings as baseline'
    )
    parser.add_argument(
        '--check', '-c',
        action='store_true',
        help='Check for changes since baseline'
    )
    parser.add_argument(
        '--generate-tasks', '-g',
        action='store_true',
        help='Generate translation task files for changed keys'
    )
    parser.add_argument(
        '--filter', '-f',
        help='Filter keys by pattern (e.g., "onboarding.", "planet.")'
    )
    parser.add_argument(
        '--resources-path', '-r',
        default=os.environ.get('RESOURCES_PATH', 'Resources'),
        help='Path to Resources directory (default: Resources, or from RESOURCES_PATH env var)'
    )
    parser.add_argument(
        '--output-dir', '-o',
        default='.',
        help='Output directory for translation task files'
    )
    
    args = parser.parse_args()
    
    if args.save_baseline:
        save_baseline(args.resources_path)
        return
    
    if args.check:
        changes, new_keys, removed_keys = check_changes(
            args.resources_path, 
            args.filter
        )
        
        print("=" * 70)
        print("ENGLISH STRING CHANGE DETECTION")
        print("=" * 70)
        print()
        
        baseline = load_baseline()
        print(f"Baseline: {baseline['timestamp']}")
        print(f"Baseline keys: {baseline['key_count']}")
        print()
        
        # Changed keys
        if changes:
            print(f"📝 CHANGED KEYS ({len(changes)}):")
            print("-" * 70)
            for key, old_val, new_val in changes[:20]:
                print(f"\nKey: {key}")
                print(f"  OLD: {old_val[:80]}...")
                print(f"  NEW: {new_val[:80]}...")
            if len(changes) > 20:
                print(f"\n... and {len(changes) - 20} more changes")
        else:
            print("✅ No changed keys")
        
        print()
        
        # New keys
        if new_keys:
            print(f"🆕 NEW KEYS ({len(new_keys)}):")
            print("-" * 70)
            for key in new_keys[:20]:
                print(f"  {key}")
            if len(new_keys) > 20:
                print(f"  ... and {len(new_keys) - 20} more")
        else:
            print("✅ No new keys")
        
        print()
        
        # Removed keys
        if removed_keys:
            print(f"🗑️  REMOVED KEYS ({len(removed_keys)}):")
            print("-" * 70)
            for key in removed_keys[:20]:
                print(f"  {key}")
            if len(removed_keys) > 20:
                print(f"  ... and {len(removed_keys) - 20} more")
        else:
            print("✅ No removed keys")
        
        print()
        print("=" * 70)
        
        # Generate translation tasks
        if args.generate_tasks and (changes or new_keys):
            tasks = generate_translation_tasks(changes, new_keys, args.resources_path)
            
            output_dir = Path(args.output_dir)
            output_dir.mkdir(exist_ok=True)
            
            print(f"\n📝 Generating translation tasks...")
            
            for lang, task_list in tasks.items():
                task_file = output_dir / f'translation_changes_{lang}.json'
                
                task_data = {
                    'generated_at': datetime.now().isoformat(),
                    'language': lang,
                    'total_tasks': len(task_list),
                    'changed_count': len([t for t in task_list if t['status'] == 'changed']),
                    'new_count': len([t for t in task_list if t['status'] == 'new']),
                    'tasks': task_list
                }
                
                with open(task_file, 'w', encoding='utf-8') as f:
                    json.dump(task_data, f, indent=2, ensure_ascii=False)
                
                print(f"  {lang}: {len(task_list)} tasks → {task_file}")
            
            print(f"\n✅ Translation task files generated in {output_dir}")
        
        # Summary
        total_affected = len(changes) + len(new_keys)
        if total_affected > 0:
            print(f"\n⚠️  {total_affected} keys need translation updates")
            print("   Run with --generate-tasks to create translation files")
        else:
            print("\n✅ All translations are up to date")
    
    if not args.save_baseline and not args.check:
        parser.print_help()


if __name__ == '__main__':
    main()
