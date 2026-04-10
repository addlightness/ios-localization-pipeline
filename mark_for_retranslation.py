#!/usr/bin/env python3
"""
Mark specific keys for retranslation (e.g., during astrology → astronomy pivot).

This tool helps when you're intentionally changing copy direction and need to
update translations across all languages.

Usage:
    # Mark keys by pattern (e.g., all astrology-related keys)
    python3 mark_for_retranslation.py --pattern "astrology" --reason "Astrology to Astronomy pivot"
    
    # Mark specific keys from a file
    python3 mark_for_retranslation.py --file keys_to_update.txt --reason "Copy refresh"
    
    # Mark keys that contain specific words
    python3 mark_for_retranslation.py --contains "zodiac" --reason "Terminology update"
    
    # Generate translation tasks for marked keys
    python3 mark_for_retranslation.py --generate-tasks
"""

import argparse
import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, List

RETRANSLATION_FILE = ".retranslation_queue.json"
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


def load_queue() -> Dict:
    """Load the retranslation queue."""
    if not os.path.exists(RETRANSLATION_FILE):
        return {'keys': {}, 'history': []}
    
    with open(RETRANSLATION_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_queue(queue: Dict):
    """Save the retranslation queue."""
    with open(RETRANSLATION_FILE, 'w', encoding='utf-8') as f:
        json.dump(queue, f, indent=2, ensure_ascii=False)


def mark_keys(keys: List[str], reason: str, resources_path: str):
    """Mark keys for retranslation."""
    queue = load_queue()
    base_path = os.path.join(resources_path, f'{BASE_LANGUAGE}.lproj', 'Localizable.strings')
    en_trans = parse_strings_file(base_path)
    
    marked_count = 0
    for key in keys:
        if key in en_trans:
            queue['keys'][key] = {
                'marked_at': datetime.now().isoformat(),
                'reason': reason,
                'en_value': en_trans[key]
            }
            marked_count += 1
    
    queue['history'].append({
        'timestamp': datetime.now().isoformat(),
        'action': 'mark',
        'reason': reason,
        'count': marked_count
    })
    
    save_queue(queue)
    print(f"✅ Marked {marked_count} keys for retranslation")
    print(f"   Reason: {reason}")


def find_keys_by_pattern(pattern: str, resources_path: str) -> List[str]:
    """Find keys matching a pattern."""
    base_path = os.path.join(resources_path, f'{BASE_LANGUAGE}.lproj', 'Localizable.strings')
    en_trans = parse_strings_file(base_path)
    
    matching_keys = []
    for key in en_trans:
        if pattern in key:
            matching_keys.append(key)
    
    return matching_keys


def find_keys_by_content(word: str, resources_path: str) -> List[str]:
    """Find keys where the base-language value contains a word."""
    base_path = os.path.join(resources_path, f'{BASE_LANGUAGE}.lproj', 'Localizable.strings')
    en_trans = parse_strings_file(base_path)
    
    word_lower = word.lower()
    matching_keys = []
    
    for key, value in en_trans.items():
        if word_lower in value.lower():
            matching_keys.append(key)
    
    return matching_keys


def generate_tasks(resources_path: str, output_dir: str = '.'):
    """Generate translation tasks for marked keys."""
    queue = load_queue()
    
    if not queue['keys']:
        print("No keys marked for retranslation")
        return
    
    base_path = os.path.join(resources_path, f'{BASE_LANGUAGE}.lproj', 'Localizable.strings')
    en_trans = parse_strings_file(base_path)
    
    languages = os.environ.get('LANGUAGES', DEFAULT_LANGUAGES).split(',')
    languages = [l.strip() for l in languages if l.strip() and l.strip() != BASE_LANGUAGE]
    
    output_path = Path(output_dir)
    output_path.mkdir(exist_ok=True)
    
    print(f"Generating translation tasks for {len(queue['keys'])} marked keys...\n")
    
    for lang in languages:
        lang_path = os.path.join(resources_path, f'{lang}.lproj', 'Localizable.strings')
        lang_trans = parse_strings_file(lang_path)
        
        tasks = []
        for key, mark_data in queue['keys'].items():
            if key not in en_trans:
                continue
            
            tasks.append({
                'key': key,
                'en': en_trans[key],
                'current_translation': lang_trans.get(key, ''),
                'reason': mark_data['reason'],
                'marked_at': mark_data['marked_at']
            })
        
        if tasks:
            task_file = output_path / f'retranslation_tasks_{lang}.json'
            
            with open(task_file, 'w', encoding='utf-8') as f:
                json.dump({
                    'generated_at': datetime.now().isoformat(),
                    'language': lang,
                    'total_tasks': len(tasks),
                    'tasks': tasks
                }, f, indent=2, ensure_ascii=False)
            
            print(f"  {lang}: {len(tasks)} tasks → {task_file}")
    
    print(f"\n✅ Translation task files generated")
    print("   After translations are complete, run with --clear to clear the queue")


def clear_queue():
    """Clear the retranslation queue."""
    queue = load_queue()
    cleared_count = len(queue['keys'])
    
    queue['keys'] = {}
    queue['history'].append({
        'timestamp': datetime.now().isoformat(),
        'action': 'clear',
        'count': cleared_count
    })
    
    save_queue(queue)
    print(f"✅ Cleared {cleared_count} keys from retranslation queue")


def show_queue():
    """Show current retranslation queue."""
    queue = load_queue()
    
    print("=" * 70)
    print("RETRANSLATION QUEUE")
    print("=" * 70)
    print()
    
    if not queue['keys']:
        print("No keys currently marked for retranslation")
        return
    
    # Group by reason
    by_reason = {}
    for key, data in queue['keys'].items():
        reason = data['reason']
        if reason not in by_reason:
            by_reason[reason] = []
        by_reason[reason].append(key)
    
    for reason, keys in by_reason.items():
        print(f"\n📝 {reason} ({len(keys)} keys)")
        print("-" * 70)
        for key in keys[:10]:
            print(f"  {key}")
        if len(keys) > 10:
            print(f"  ... and {len(keys) - 10} more")
    
    print()
    print(f"Total: {len(queue['keys'])} keys marked for retranslation")
    
    if queue['history']:
        print(f"\nHistory:")
        for entry in queue['history'][-5:]:
            print(f"  {entry['timestamp']}: {entry['action']} - {entry.get('reason', '')} ({entry['count']} keys)")


def main():
    parser = argparse.ArgumentParser(
        description='Mark keys for retranslation during copy changes.'
    )
    parser.add_argument(
        '--pattern', '-p',
        help='Mark keys matching pattern (e.g., "astrology", "onboarding")'
    )
    parser.add_argument(
        '--contains', '-c',
        help='Mark keys where the base-language value contains word'
    )
    parser.add_argument(
        '--file', '-f',
        help='File containing keys to mark (one per line)'
    )
    parser.add_argument(
        '--keys', '-k',
        nargs='+',
        help='Specific keys to mark'
    )
    parser.add_argument(
        '--reason', '-r',
        help='Reason for retranslation (e.g., "Astrology to Astronomy pivot")'
    )
    parser.add_argument(
        '--generate-tasks', '-g',
        action='store_true',
        help='Generate translation tasks for marked keys'
    )
    parser.add_argument(
        '--show', '-s',
        action='store_true',
        help='Show current retranslation queue'
    )
    parser.add_argument(
        '--clear',
        action='store_true',
        help='Clear the retranslation queue'
    )
    parser.add_argument(
        '--resources-path', '-r',
        default=os.environ.get('RESOURCES_PATH', 'Resources'),
        help='Path to Resources directory (default: Resources, or from RESOURCES_PATH env var)'
    )
    parser.add_argument(
        '--output-dir', '-o',
        default='.',
        help='Output directory for task files'
    )
    
    args = parser.parse_args()
    
    if args.show:
        show_queue()
        return
    
    if args.clear:
        clear_queue()
        return
    
    if args.generate_tasks:
        generate_tasks(args.resources_path, args.output_dir)
        return
    
    # Mark keys
    keys_to_mark = []
    
    if args.pattern:
        pattern_keys = find_keys_by_pattern(args.pattern, args.resources_path)
        print(f"Found {len(pattern_keys)} keys matching pattern '{args.pattern}'")
        keys_to_mark.extend(pattern_keys)
    
    if args.contains:
        content_keys = find_keys_by_content(args.contains, args.resources_path)
        print(f"Found {len(content_keys)} keys containing '{args.contains}'")
        keys_to_mark.extend(content_keys)
    
    if args.file:
        with open(args.file, 'r') as f:
            file_keys = [line.strip() for line in f if line.strip()]
        print(f"Loaded {len(file_keys)} keys from file")
        keys_to_mark.extend(file_keys)
    
    if args.keys:
        print(f"Using {len(args.keys)} keys from command line")
        keys_to_mark.extend(args.keys)
    
    if keys_to_mark:
        if not args.reason:
            print("❌ --reason is required when marking keys")
            sys.exit(1)
        # Remove duplicates
        keys_to_mark = list(set(keys_to_mark))
        mark_keys(keys_to_mark, args.reason, args.resources_path)
    else:
        print("No keys to mark. Use --pattern, --contains, --file, or --keys")


if __name__ == '__main__':
    main()
