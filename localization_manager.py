#!/usr/bin/env python3
"""
iOS Localization Manager

A comprehensive tool for managing iOS .strings localization files with:
- Automatic timestamped backups
- Key parity analysis across all languages
- Duplicate detection and removal
- CSV export/import for translation workflows
- Consistent formatting and alphabetical sorting

Usage:
    python3 localization_manager.py backup           # Create timestamped backup
    python3 localization_manager.py analyze          # Analyze localization status
    python3 localization_manager.py export           # Export to CSV for translation
    python3 localization_manager.py import <csv>     # Import translations from CSV
    python3 localization_manager.py cleanup          # Remove duplicates, sort alphabetically
    python3 localization_manager.py restore <backup> # Restore from backup

Configuration:
    Set RESOURCES_PATH environment variable or use --resources-path flag
    Default: ./Resources (relative to script location)
"""
# Short description: All-in-one CLI for backups, parity analysis, CSV export/import, and cleanup of iOS localization strings.

import os
import re
import csv
import shutil
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Set, Tuple
from collections import defaultdict

# Configuration
BASE_DIR = Path(os.environ.get("RESOURCES_PATH", Path(__file__).parent / "Resources"))
BACKUP_DIR = Path(os.environ.get("LOCALIZATION_BACKUP_DIR", Path(__file__).parent / "localization_backups"))
DEFAULT_LANGUAGES = ["en", "es", "de", "fr", "ja", "pt-BR", "it", "ko", "zh-Hans", "zh-Hant", "ru", "ar", "hi"]
LANGUAGES = [lang.strip() for lang in os.environ.get("LANGUAGES", ",".join(DEFAULT_LANGUAGES)).split(",") if lang.strip()]
BASE_LANGUAGE = os.environ.get("BASE_LANGUAGE", "en")
IGNORE_UNTRANSLATED_KEYS = {
    "%@",
    "%@ %@",
    "%@, %@",
    "%@°",
    "astrology.home.coming.up.exact",
    "astrology.home.coming.up.time",
    "astrology.home.moon.phase",
    "birthchart.city.result",
    "birthchart.location.format",
    "calendar.gmt",
    "calendar.gmt.offset",
    "calendar.utc",
    "coming.up.time",
    "home.lunea",
    "horoscope.sign.dates",
    "location.region_country",
    "onboarding.starshelp.char_count",
    "onboarding.welcome.subtitle",
    "oracle.credits.count",
    "paywall.plan.price.period",
    "test.nasa.degree",
    "allsigns.utc",
    "•",
    "℞",
    "⏰",
    "☀️",
    "☽",
    "☾",
    "☿",
    "♀",
    "♂",
    "♃",
    "♄",
    "♅",
    "♆",
    "♇",
    "✨",
    "⭐",
    "🌅",
    "🌌",
    "🌕",
    "🌙",
    "🌟",
    "📍",
    "🔔",
    "🔭",
    "🔮",
    "🚀 %@",
    "🧭",
}

if BASE_LANGUAGE not in LANGUAGES:
    LANGUAGES = [BASE_LANGUAGE] + LANGUAGES


class LocalizationEntry:
    """Represents a single localization key-value pair with optional comment."""

    def __init__(self, key: str, value: str, comment: str = ""):
        self.key = key
        self.value = value
        self.comment = comment

    def __repr__(self):
        return f'LocalizationEntry(key="{self.key}", value="{self.value}")'


class LocalizationFile:
    """Represents a .strings localization file."""

    def __init__(self, language: str, filepath: Path):
        self.language = language
        self.filepath = filepath
        self.entries: Dict[str, LocalizationEntry] = {}
        self.parse()

    def parse(self):
        """Parse .strings file into key-value pairs."""
        if not self.filepath.exists():
            print(f"⚠️  Warning: {self.filepath} does not exist")
            return

        with open(self.filepath, 'r', encoding='utf-8') as f:
            content = f.read()

        # Pattern for .strings format: "key" = "value";
        # With optional /* comment */ before
        comment_pattern = r'/\*\s*(.*?)\s*\*/'
        entry_pattern = r'"([^"]+)"\s*=\s*"([^"]*)"\s*;'

        lines = content.split('\n')
        current_comment = ""

        for line in lines:
            line = line.strip()

            # Check for comment
            comment_match = re.match(comment_pattern, line)
            if comment_match:
                current_comment = comment_match.group(1)
                continue

            # Check for key-value pair
            entry_match = re.match(entry_pattern, line)
            if entry_match:
                key = entry_match.group(1)
                value = entry_match.group(2)

                # Check for duplicates
                if key in self.entries:
                    print(f"⚠️  Duplicate key found in {self.language}: {key}")

                self.entries[key] = LocalizationEntry(key, value, current_comment)
                current_comment = ""

    def write(self, sorted_keys: List[str] = None):
        """Write entries back to .strings file with consistent formatting."""
        if sorted_keys is None:
            sorted_keys = sorted(self.entries.keys())

        with open(self.filepath, 'w', encoding='utf-8') as f:
            f.write("/* MoonDaily Localization Strings */\n")
            f.write(f"/* Language: {self.language} */\n")
            f.write(f"/* Last Updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} */\n\n")

            for key in sorted_keys:
                if key not in self.entries:
                    continue

                entry = self.entries[key]

                # Write comment if present
                if entry.comment:
                    f.write(f"/* {entry.comment} */\n")

                # Write key-value pair
                # Escape quotes in value
                escaped_value = entry.value.replace('"', '\\"')
                f.write(f'"{key}" = "{escaped_value}";\n\n')

    def get_keys(self) -> Set[str]:
        """Get all keys in this file."""
        return set(self.entries.keys())


class LocalizationManager:
    """Main manager for all localization operations."""

    def __init__(self):
        self.files: Dict[str, LocalizationFile] = {}
        self.load_all()

    def load_all(self):
        """Load all localization files."""
        print(f"📂 Loading localization files from: {BASE_DIR}")

        for lang in LANGUAGES:
            filepath = BASE_DIR / f"{lang}.lproj" / "Localizable.strings"
            self.files[lang] = LocalizationFile(lang, filepath)

        print(f"✅ Loaded {len(self.files)} language files\n")

    def backup(self) -> Path:
        """Create timestamped backup of all localization files."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = BACKUP_DIR / f"backup_{timestamp}"
        backup_path.mkdir(parents=True, exist_ok=True)

        print(f"💾 Creating backup: {backup_path}")

        for lang in LANGUAGES:
            source = BASE_DIR / f"{lang}.lproj" / "Localizable.strings"
            if source.exists():
                dest_dir = backup_path / f"{lang}.lproj"
                dest_dir.mkdir(parents=True, exist_ok=True)
                dest = dest_dir / "Localizable.strings"
                shutil.copy2(source, dest)
                print(f"   ✓ Backed up {lang}")

        print(f"✅ Backup complete: {backup_path}\n")
        return backup_path

    def restore(self, backup_path: Path):
        """Restore localization files from backup."""
        if not backup_path.exists():
            print(f"❌ Backup not found: {backup_path}")
            return

        print(f"♻️  Restoring from backup: {backup_path}")

        for lang in LANGUAGES:
            source = backup_path / f"{lang}.lproj" / "Localizable.strings"
            if source.exists():
                dest_dir = BASE_DIR / f"{lang}.lproj"
                dest_dir.mkdir(parents=True, exist_ok=True)
                dest = dest_dir / "Localizable.strings"
                shutil.copy2(source, dest)
                print(f"   ✓ Restored {lang}")

        print(f"✅ Restore complete\n")

    def analyze(self) -> Dict:
        """Analyze localization status across all languages."""
        print("🔍 Analyzing localization files...\n")

        # Get base language keys (English)
        base_keys = self.files[BASE_LANGUAGE].get_keys()
        print(f"📊 Base language ({BASE_LANGUAGE}) has {len(base_keys)} keys\n")

        analysis = {
            "base_keys": base_keys,
            "missing_keys": defaultdict(set),
            "untranslated_keys": defaultdict(set),
            "duplicate_keys": defaultdict(list),
            "extra_keys": defaultdict(set)
        }

        # Analyze each language
        for lang in LANGUAGES:
            if lang == BASE_LANGUAGE:
                continue

            lang_file = self.files[lang]
            lang_keys = lang_file.get_keys()

            # Find missing keys
            missing = base_keys - lang_keys
            analysis["missing_keys"][lang] = missing

            # Find extra keys (exist in language but not in base)
            extra = lang_keys - base_keys
            analysis["extra_keys"][lang] = extra

            # Find untranslated keys (value matches English value)
            base_file = self.files[BASE_LANGUAGE]
            for key in lang_keys & base_keys:  # Intersection
                lang_value = lang_file.entries[key].value
                base_value = base_file.entries[key].value

                # If values match exactly, it's likely untranslated
                if lang_value == base_value and lang != BASE_LANGUAGE:
                    if key in IGNORE_UNTRANSLATED_KEYS:
                        continue
                    analysis["untranslated_keys"][lang].add(key)

        # Print analysis
        self._print_analysis(analysis)

        return analysis

    def _print_analysis(self, analysis: Dict):
        """Print analysis results in a readable format."""
        print("=" * 80)
        print("LOCALIZATION ANALYSIS REPORT")
        print("=" * 80)
        print()

        # Summary
        total_missing = sum(len(keys) for keys in analysis["missing_keys"].values())
        total_untranslated = sum(len(keys) for keys in analysis["untranslated_keys"].values())
        total_extra = sum(len(keys) for keys in analysis["extra_keys"].values())

        print(f"📈 Summary:")
        print(f"   Total base keys: {len(analysis['base_keys'])}")
        print(f"   Missing keys: {total_missing}")
        print(f"   Untranslated keys: {total_untranslated}")
        print(f"   Extra keys: {total_extra}")
        print()

        # Per-language breakdown
        print("📋 Per-Language Breakdown:")
        print()

        for lang in LANGUAGES:
            if lang == BASE_LANGUAGE:
                continue

            missing = len(analysis["missing_keys"][lang])
            untranslated = len(analysis["untranslated_keys"][lang])
            extra = len(analysis["extra_keys"][lang])
            total_keys = len(self.files[lang].get_keys())
            completeness = ((total_keys - untranslated) / len(analysis['base_keys']) * 100) if analysis['base_keys'] else 0

            status = "✅" if missing == 0 and untranslated == 0 else "⚠️"

            print(f"{status} {lang:10} | Keys: {total_keys:4} | Missing: {missing:3} | Untranslated: {untranslated:3} | Extra: {extra:3} | Complete: {completeness:5.1f}%")

            # Show first few missing keys
            if missing > 0:
                missing_list = list(analysis["missing_keys"][lang])[:5]
                print(f"              Missing keys: {', '.join(missing_list)}")
                if missing > 5:
                    print(f"              ... and {missing - 5} more")

        print()
        print("=" * 80)
        print()

    def export_csv(self, output_path: Path = None):
        """Export all keys and translations to CSV for easy editing."""
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = Path(__file__).parent / f"localization_export_{timestamp}.csv"

        print(f"📤 Exporting to CSV: {output_path}")

        # Get all keys from base language, sorted
        base_keys = sorted(self.files[BASE_LANGUAGE].get_keys())

        with open(output_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)

            # Header
            header = ["Key"] + LANGUAGES
            writer.writerow(header)

            # Data rows
            for key in base_keys:
                row = [key]

                for lang in LANGUAGES:
                    if key in self.files[lang].entries:
                        value = self.files[lang].entries[key].value
                        row.append(value)
                    else:
                        row.append("")  # Missing key

                writer.writerow(row)

        print(f"✅ Exported {len(base_keys)} keys to {output_path}\n")
        return output_path

    def import_csv(self, csv_path: Path):
        """Import translations from CSV file."""
        print(f"📥 Importing from CSV: {csv_path}")

        if not csv_path.exists():
            print(f"❌ CSV file not found: {csv_path}")
            return

        # Create backup first
        backup_path = self.backup()

        try:
            with open(csv_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)

                count = 0
                for row in reader:
                    key = row["Key"]

                    for lang in LANGUAGES:
                        if lang not in row:
                            continue

                        value = row[lang]

                        # Skip empty values
                        if not value:
                            continue

                        # Update or create entry
                        if key in self.files[lang].entries:
                            self.files[lang].entries[key].value = value
                        else:
                            self.files[lang].entries[key] = LocalizationEntry(key, value)

                        count += 1

            print(f"✅ Imported {count} translations from CSV\n")

            # Write updated files
            self.write_all()

        except Exception as e:
            print(f"❌ Import failed: {e}")
            print(f"♻️  Restoring from backup: {backup_path}")
            self.restore(backup_path)

    def cleanup(self):
        """Remove duplicates and sort all files alphabetically."""
        print("🧹 Cleaning up localization files...")

        # Create backup first
        backup_path = self.backup()

        try:
            # Get sorted keys from base language
            base_keys = sorted(self.files[BASE_LANGUAGE].get_keys())

            # Remove duplicates (already handled in parsing, but ensure unique keys)
            for lang in LANGUAGES:
                lang_file = self.files[lang]
                unique_entries = {}

                for key, entry in lang_file.entries.items():
                    if key in unique_entries:
                        print(f"   Removing duplicate: {lang}/{key}")
                    unique_entries[key] = entry

                lang_file.entries = unique_entries

            # Write all files with sorted keys
            self.write_all(sorted_keys=base_keys)

            print(f"✅ Cleanup complete\n")

        except Exception as e:
            print(f"❌ Cleanup failed: {e}")
            print(f"♻️  Restoring from backup: {backup_path}")
            self.restore(backup_path)

    def write_all(self, sorted_keys: List[str] = None):
        """Write all localization files."""
        print("💾 Writing localization files...")

        for lang in LANGUAGES:
            self.files[lang].write(sorted_keys)
            print(f"   ✓ Wrote {lang}")

        print(f"✅ All files written\n")


def main():
    import sys

    if len(sys.argv) < 2:
        print(__doc__)
        return

    command = sys.argv[1]
    manager = LocalizationManager()

    if command == "backup":
        manager.backup()

    elif command == "analyze":
        manager.analyze()

    elif command == "export":
        manager.export_csv()

    elif command == "import":
        if len(sys.argv) < 3:
            print("❌ Please provide CSV file path")
            print("Usage: python3 localization_manager.py import <csv_file>")
            return
        csv_path = Path(sys.argv[2])
        manager.import_csv(csv_path)

    elif command == "cleanup":
        manager.cleanup()

    elif command == "restore":
        if len(sys.argv) < 3:
            print("❌ Please provide backup path")
            print("Usage: python3 localization_manager.py restore <backup_path>")
            # List available backups
            if BACKUP_DIR.exists():
                backups = sorted(BACKUP_DIR.glob("backup_*"))
                if backups:
                    print("\nAvailable backups:")
                    for backup in backups:
                        print(f"  - {backup.name}")
            return
        backup_path = Path(sys.argv[2])
        manager.restore(backup_path)

    else:
        print(f"❌ Unknown command: {command}")
        print(__doc__)


if __name__ == "__main__":
    main()
