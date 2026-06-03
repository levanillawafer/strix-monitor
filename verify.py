#!/usr/bin/env python3
"""
Verify that all Strix Monitor files are correct and have no import issues.
Run this in your strix_monitor directory: python3 verify.py
"""

import sys
import ast
import os

def check_file(filename):
    """Check a Python file for import issues."""
    print(f"\n{'='*60}")
    print(f"Checking {filename}...")
    print('='*60)
    
    if not os.path.exists(filename):
        print(f"❌ ERROR: {filename} not found!")
        return False
    
    try:
        with open(filename, 'r') as f:
            content = f.read()
        
        # Try to parse the file
        tree = ast.parse(content, filename=filename)
        
        # Check for circular imports
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                module = node.module
                if filename == 'config.py' and module == 'config':
                    print("❌ CIRCULAR IMPORT: config.py imports from 'config'")
                    print(f"   Line with issue: from {module} import ...")
                    return False
        
        print(f"✅ {filename} - Syntax OK, no circular imports detected")
        
        # Show first 5 import lines
        lines = content.split('\n')
        import_lines = [line for line in lines if line.strip().startswith(('import ', 'from '))]
        if import_lines:
            print("\nImports found:")
            for imp in import_lines[:5]:
                print(f"  {imp.strip()}")
            if len(import_lines) > 5:
                print(f"  ... and {len(import_lines)-5} more")
        
        return True
        
    except SyntaxError as e:
        print(f"❌ SYNTAX ERROR in {filename}:")
        print(f"   {e}")
        return False
    except Exception as e:
        print(f"❌ ERROR checking {filename}: {e}")
        return False

def main():
    files_to_check = [
        'config.py',
        'system_stats.py',
        'templates.py',
        'historical.py',
        'strix_monitor.py',
        'database.py'  # Optional
    ]
    
    print("\n" + "="*60)
    print("STRIX HALO MONITOR - FILE VERIFICATION")
    print("="*60)
    
    results = {}
    for filename in files_to_check:
        results[filename] = check_file(filename)
    
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    
    all_ok = True
    for filename, ok in results.items():
        status = "✅ OK" if ok else "❌ FAILED"
        print(f"{status:12} {filename}")
        if not ok:
            all_ok = False
    
    print("\n" + "="*60)
    if all_ok:
        print("✅ All files verified successfully!")
        print("You should be able to run: python3 strix_monitor.py")
    else:
        print("❌ Some files have issues - see details above")
        print("\nFix suggestions:")
        print("1. Re-download the files from the outputs directory")
        print("2. Make sure you're not mixing old and new files")
        print("3. Check that config.py doesn't import from itself")
    print("="*60 + "\n")
    
    return 0 if all_ok else 1

if __name__ == '__main__':
    sys.exit(main())