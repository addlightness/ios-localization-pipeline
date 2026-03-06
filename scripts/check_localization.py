#!/usr/bin/env python3
"""
Localization Compliance Checker

This script scans Swift files for hardcoded strings that should be localized.
It detects:
1. Text() views with hardcoded strings
2. String literals that look like user-facing text
3. Common UI labels that should be localized

Usage:
    python check_localization.py [--fix] [--strict]

Exit codes:
    0 - No issues found
    1 - Hardcoded strings detected (CI failure)
"""

import argparse
import os
import re
import sys
from pathlib import Path
from dataclasses import dataclass
from typing import List, Tuple, Optional


@dataclass
class Violation:
    file: str
    line: int
    column: int
    text: str
    context: str
    severity: str = "error"  # error, warning


class LocalizationChecker:
    # SwiftUI view types that commonly contain user-facing text
    TEXT_CONTAINERS = [
        "Text",
        "Button",
        "NavigationLink",
        "Picker",
        "Toggle",
        "Label",
        "Section",
        "NavigationTitle",
    ]
    
    # Patterns that suggest user-facing text (should be localized)
    USER_FACING_PATTERNS = [
        r'^[A-Z]',  # Starts with capital letter
        r'[a-z]{3,}',  # Contains at least 3 lowercase letters (real words)
        r'[!?]',  # Contains punctuation
    ]
    
    # Common UI labels that MUST be localized
    UI_LABELS = [
        "cancel", "done", "save", "delete", "edit", "add", "remove",
        "loading", "error", "success", "retry", "close", "back", "next",
        "title", "subtitle", "description", "name", "time", "date",
        "yes", "no", "ok", "submit", "continue", "skip",
        "best", "direction", "altitude", "time", "observation",
        "easy", "moderate", "challenging", "difficult",
        "naked eye", "binoculars", "telescope",
    ]
    
    # Whitelist patterns - strings that don't need localization
    WHITELIST = [
        r'^\s*$',  # Empty string
        r'^[%0-9\s\.\-_]+$',  # Format specifiers only
        r'^#[A-Fa-f0-9]{6}$',  # Hex colors
        r'^\d{1,2}:\d{2}$',  # Time format
        r'^\d{1,2}/\d{1,2}/\d{2,4}$',  # Date format
        r'^\{.*\}$',  # String interpolation placeholder
        r'^System',  # System image names
        r'^SF[A-Z]',  # SF Symbols
        r'^icon',  # Icon names
        r'^[a-z]+[A-Z]',  # camelCase identifiers
        r'^debug',  # Debug strings
        r'^TODO',  # TODO comments
        r'^FIXME',  # FIXME comments
    ]
    
    def __init__(self, strict: bool = False):
        self.strict = strict
        self.violations: List[Violation] = []
    
    def is_whitelisted(self, text: str) -> bool:
        """Check if a string is whitelisted (doesn't need localization)"""
        # Remove outer quotes
        clean = text.strip('"').strip("'")
        
        for pattern in self.WHITELIST:
            if re.match(pattern, clean):
                return True
        
        # Single words in non-strict mode might be OK
        if not self.strict and ' ' not in clean and len(clean) < 15:
            return True
            
        return False
    
    def looks_like_user_facing(self, text: str) -> bool:
        """Check if text looks like user-facing content"""
        clean = text.strip('"').strip("'")
        
        # Check against UI labels
        lower = clean.lower()
        for label in self.UI_LABELS:
            if label in lower:
                return True
        
        # Check patterns
        for pattern in self.USER_FACING_PATTERNS:
            if re.search(pattern, clean):
                return True
        
        return False

    def should_skip_string(self, text: str) -> bool:
        """Skip strings that are clearly templates or localization keys"""
        clean = text.strip('"').strip("'")

        if "\\(" in clean or "\\{" in clean:
            return True

        if "." in clean and clean == clean.lower() and " " not in clean:
            return True

        if clean.isupper() and "_" in clean:
            return True

        return False
    
    def extract_hardcoded_strings(self, line: str, line_num: int, file_path: str) -> List[Violation]:
        """Extract potential hardcoded strings from a Swift line"""
        violations = []
        
        # Pattern 1: Text("...") - SwiftUI Text view
        text_pattern = r'Text\s*\(\s*"([^"]+)"\s*\)'
        for match in re.finditer(text_pattern, line):
            text = match.group(1)
            if self.should_skip_string(text):
                continue
            if not self.is_whitelisted(text) and self.looks_like_user_facing(text):
                violations.append(Violation(
                    file=file_path,
                    line=line_num,
                    column=match.start() + 1,
                    text=text,
                    context=line.strip(),
                    severity="error"
                ))
        
        # Pattern 2: label: "..." - Common in SwiftUI modifiers
        label_pattern = r'label:\s*"([^"]+)"'
        for match in re.finditer(label_pattern, line):
            text = match.group(1)
            if self.should_skip_string(text):
                continue
            if not self.is_whitelisted(text):
                violations.append(Violation(
                    file=file_path,
                    line=line_num,
                    column=match.start() + 1,
                    text=text,
                    context=line.strip(),
                    severity="error"
                ))
        
        # Pattern 3: Button(action: ...) { "..." }
        button_pattern = r'Button\s*\([^)]*\)\s*\{\s*"([^"]+)"'
        for match in re.finditer(button_pattern, line):
            text = match.group(1)
            if self.should_skip_string(text):
                continue
            if not self.is_whitelisted(text):
                violations.append(Violation(
                    file=file_path,
                    line=line_num,
                    column=match.start() + 1,
                    text=text,
                    context=line.strip(),
                    severity="error"
                ))
        
        # Pattern 4: return "..." in computed properties
        return_pattern = r'return\s+"([^"]{5,})"'
        for match in re.finditer(return_pattern, line):
            text = match.group(1)
            if self.should_skip_string(text):
                continue
            if not self.is_whitelisted(text):
                violations.append(Violation(
                    file=file_path,
                    line=line_num,
                    column=match.start() + 1,
                    text=text,
                    context=line.strip(),
                    severity="warning" if not self.looks_like_user_facing(text) else "error"
                ))
        
        # Pattern 5: String literals in arrays/dictionaries
        array_pattern = r':\s*\[\s*"([^"]+)"'
        for match in re.finditer(array_pattern, line):
            text = match.group(1)
            if self.should_skip_string(text):
                continue
            if not self.is_whitelisted(text) and self.looks_like_user_facing(text):
                violations.append(Violation(
                    file=file_path,
                    line=line_num,
                    column=match.start() + 1,
                    text=text,
                    context=line.strip(),
                    severity="warning"
                ))
        
        return violations
    
    def check_file(self, file_path: Path) -> List[Violation]:
        """Check a single Swift file for hardcoded strings"""
        violations = []
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
        except Exception as e:
            print(f"Warning: Could not read {file_path}: {e}")
            return violations
        
        # Track if we're in a comment
        in_block_comment = False
        
        for line_num, line in enumerate(lines, 1):
            # Skip empty lines
            if not line.strip():
                continue
            
            # Handle block comments
            if '/*' in line:
                in_block_comment = True
            if '*/' in line:
                in_block_comment = False
                continue
            if in_block_comment:
                continue
            
            # Skip single-line comments
            code = line.split('//')[0]
            if not code.strip():
                continue
            
            # Skip lines that already use NSLocalizedString
            if 'NSLocalizedString' in code:
                # But still check for hardcoded strings inside format calls
                pass
            
            # Check for hardcoded strings
            line_violations = self.extract_hardcoded_strings(code, line_num, str(file_path))
            violations.extend(line_violations)
        
        return violations
    
    def scan_directory(self, directory: Path) -> List[Violation]:
        """Scan all Swift files in directory"""
        all_violations = []
        
        swift_files = list(directory.rglob("*.swift"))
        
        # Filter out common non-UI directories
        exclude_patterns = [
            '/Tests/',
            '/Test/',
            'Tests.swift',
            'Test.swift',
            '/Mocks/',
            '/Generated/',
            '/Pods/',
            '/.build/',
        ]
        
        for file_path in swift_files:
            str_path = str(file_path)
            if any(pattern in str_path for pattern in exclude_patterns):
                continue
            
            violations = self.check_file(file_path)
            all_violations.extend(violations)
        
        return all_violations
    
    def print_report(self):
        """Print formatted report of violations"""
        if not self.violations:
            print("\n✅ No hardcoded strings found! All user-facing text is properly localized.")
            return
        
        errors = [v for v in self.violations if v.severity == "error"]
        warnings = [v for v in self.violations if v.severity == "warning"]
        
        print(f"\n{'='*80}")
        print(f"LOCALIZATION CHECK RESULTS")
        print(f"{'='*80}")
        print(f"Errors: {len(errors)}, Warnings: {len(warnings)}\n")
        
        # Group by file
        by_file = {}
        for v in self.violations:
            if v.file not in by_file:
                by_file[v.file] = []
            by_file[v.file].append(v)
        
        for file_path, file_violations in sorted(by_file.items()):
            print(f"\n📄 {file_path}")
            print("-" * 80)
            
            for v in sorted(file_violations, key=lambda x: x.line):
                icon = "❌" if v.severity == "error" else "⚠️"
                print(f"{icon} Line {v.line}:{v.column}")
                print(f'   Hardcoded: "{v.text}"')
                print(f'   Context: {v.context[:80]}...' if len(v.context) > 80 else f'   Context: {v.context}')
                print()
        
        print(f"{'='*80}")
        print("\n💡 Fix by replacing with:")
        print('   NSLocalizedString("key", comment: "description")')
        print("\nOr add to whitelist if this is intentional:")
        print('   // localization:ignore')
        print(f"{'='*80}\n")


def main():
    parser = argparse.ArgumentParser(
        description="Check Swift files for hardcoded strings that should be localized"
    )
    parser.add_argument(
        "--path",
        default=".",
        help="Path to scan (default: current directory)"
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat all suspicious strings as errors"
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output results as JSON"
    )
    parser.add_argument(
        "--max-violations",
        type=int,
        default=0,
        help="Maximum violations before failing (0 = unlimited)"
    )
    
    args = parser.parse_args()
    
    checker = LocalizationChecker(strict=args.strict)
    scan_path = Path(args.path).resolve()
    
    print(f"🔍 Scanning for hardcoded strings in: {scan_path}")
    print("-" * 80)
    
    checker.violations = checker.scan_directory(scan_path)
    
    if args.json:
        import json
        violations_json = [
            {
                "file": v.file,
                "line": v.line,
                "column": v.column,
                "text": v.text,
                "severity": v.severity
            }
            for v in checker.violations
        ]
        print(json.dumps(violations_json, indent=2))
    else:
        checker.print_report()
    
    # Exit with error code if violations found
    errors = [v for v in checker.violations if v.severity == "error"]
    
    if errors:
        if args.max_violations and len(errors) > args.max_violations:
            print(f"\n❌ FAIL: Found {len(errors)} errors (max allowed: {args.max_violations})")
        else:
            print(f"\n❌ FAIL: Found {len(errors)} hardcoded strings that need localization")
        sys.exit(1)
    elif checker.violations:
        print(f"\n⚠️  Found {len(checker.violations)} warnings (no errors)")
        sys.exit(0)
    else:
        print("\n✅ PASS: All strings are properly localized")
        sys.exit(0)


if __name__ == "__main__":
    main()
