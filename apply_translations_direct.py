#!/usr/bin/env python3
"""
Apply translations directly to .strings files from JSON batch files.

This script bypasses the CSV import/export workflow and updates .strings files
directly using regex substitution. This is more reliable for bulk translations
as it avoids CSV synchronization issues.

Usage:
    python3 apply_translations_direct.py --lang de --input translation_batch_de.json
    python3 apply_translations_direct.py --all --input-dir ./translation_batches
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Dict, Tuple


def parse_strings_file(filepath: str) -> Dict[str, str]:
    """Parse a .strings file and return a dict of key-value pairs."""
    translations = {}
    if not os.path.exists(filepath):
        return translations
    
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Pattern to match "key" = "value";
    # Handles escaped quotes and multi-line values
    pattern = r'"([^"]+)"\s*=\s*"(.*?)";'
    matches = re.findall(pattern, content, re.DOTALL)
    
    for key, value in matches:
        translations[key] = value
    
    return translations


def update_strings_file(lang: str, translations: Dict[str, str], resources_path: str) -> Tuple[int, int]:
    """
    Apply translations directly to a .strings file.
    
    Args:
        lang: Language code (e.g., 'de', 'fr', 'ja')
        translations: Dictionary of key -> translated_value
        resources_path: Path to Resources directory
    
    Returns:
        Tuple of (updated_count, skipped_count)
    """
    filepath = os.path.join(resources_path, f"{lang}.lproj", "Localizable.strings")
    
    if not os.path.exists(filepath):
        print(f"❌ File not found: {filepath}")
        return 0, 0
    
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    updated = 0
    skipped = 0
    
    for key, new_val in translations.items():
        # Pattern to match the key and its current value
        # Handles escaped quotes in the key
        escaped_key = re.escape(key)
        pattern = rf'("{escaped_key}"\s*=\s*")(.*?)";'
        
        # Check if key exists in file
        if not re.search(pattern, content, re.DOTALL):
            print(f"  ⚠️  Key not found: {key}")
            skipped += 1
            continue
        
        # Replace the value while preserving the key and formatting
        def replacer(match):
            return match.group(1) + new_val + '"'
        
        new_content, count = re.subn(pattern, replacer, content, count=1, flags=re.DOTALL)
        
        if count > 0:
            content = new_content
            updated += 1
        else:
            skipped += 1
    
    # Write updated content back
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(content)
    
    return updated, skipped


def load_translations(json_file: str) -> Dict[str, str]:
    """Load translations from a JSON file."""
    with open(json_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    # Support both formats:
    # { "translations": { "key": "value" } }
    # { "key": "value" }
    if 'translations' in data:
        return data['translations']
    return data


def main():
    parser = argparse.ArgumentParser(
        description='Apply translations directly to .strings files from JSON batch files.'
    )
    parser.add_argument(
        '--lang', '-l',
        help='Language code (e.g., de, fr, ja)'
    )
    parser.add_argument(
        '--input', '-i',
        help='Path to JSON file containing translations'
    )
    parser.add_argument(
        '--all', '-a',
        action='store_true',
        help='Process all JSON files in input-dir'
    )
    parser.add_argument(
        '--input-dir', '-d',
        default='.',
        help='Directory containing translation_batch_*.json files (default: current directory)'
    )
    parser.add_argument(
        '--resources-path', '-r',
        default=os.environ.get('RESOURCES_PATH', 'Resources'),
        help='Path to Resources directory (default: Resources, or from RESOURCES_PATH env var)'
    )
    parser.add_argument(
        '--dry-run', '-n',
        action='store_true',
        help='Show what would be updated without making changes'
    )
    
    args = parser.parse_args()
    
    # Validate arguments
    if not args.all and (not args.lang or not args.input):
        parser.error("Either specify --lang and --input, or use --all")
    
    if args.all:
        # Process all translation_batch_*.json files
        input_dir = Path(args.input_dir)
        json_files = sorted(input_dir.glob('translation_batch_*.json'))
        
        if not json_files:
            print(f"❌ No translation_batch_*.json files found in {input_dir}")
            sys.exit(1)
        
        print(f"Found {len(json_files)} translation batch files\n")
        
        total_updated = 0
        total_skipped = 0
        
        for json_file in json_files:
            # Extract language from filename (e.g., translation_batch_de_final.json -> de)
            match = re.search(r'translation_batch_([a-zA-Z-]+)', json_file.name)
            if not match:
                print(f"⚠️  Could not extract language from {json_file.name}, skipping")
                continue
            
            lang = match.group(1)
            print(f"Processing {lang} from {json_file.name}...")
            
            try:
                translations = load_translations(str(json_file))
                print(f"  Loaded {len(translations)} translations")
                
                if args.dry_run:
                    print(f"  [DRY RUN] Would update {len(translations)} keys")
                    continue
                
                updated, skipped = update_strings_file(lang, translations, args.resources_path)
                print(f"  ✅ Updated: {updated}, ⚠️  Skipped: {skipped}")
                total_updated += updated
                total_skipped += skipped
                
            except Exception as e:
                print(f"  ❌ Error: {e}")
        
        print(f"\n{'='*50}")
        print(f"Total: Updated {total_updated}, Skipped {total_skipped}")
    
    else:
        # Process single language
        if not os.path.exists(args.input):
            print(f"❌ Input file not found: {args.input}")
            sys.exit(1)
        
        print(f"Loading translations from {args.input}...")
        translations = load_translations(args.input)
        print(f"Loaded {len(translations)} translations\n")
        
        if args.dry_run:
            print(f"[DRY RUN] Would update {len(translations)} keys in {args.lang}")
            for key in list(translations.keys())[:5]:
                print(f"  - {key}")
            if len(translations) > 5:
                print(f"  ... and {len(translations) - 5} more")
            sys.exit(0)
        
        print(f"Applying translations to {args.lang}...")
        updated, skipped = update_strings_file(args.lang, translations, args.resources_path)
        
        print(f"\n{'='*50}")
        print(f"✅ Updated: {updated}")
        print(f"⚠️  Skipped: {skipped}")


if __name__ == '__main__':
    main()
