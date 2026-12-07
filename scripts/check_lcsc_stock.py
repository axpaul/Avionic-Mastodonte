#!/usr/bin/env python3
"""
Check live JLCPCB / LCSC stock and Basic/Extended library status for all components
in any KiCad 8/9/10 project (auto-discovers *.kicad_sch at repo root, or reads a CSV BOM).

Usage:
    python scripts/check_lcsc_stock.py [--project-dir .] [--low-threshold 500] [--fail-on-oos] [--summary-file path.md]
"""

import argparse
import csv
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
    'Accept': 'application/json, text/plain, */*',
}


def find_balanced(text, start):
    depth = 0
    in_str = False
    esc = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == '\\':
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == '(':
                depth += 1
            elif ch == ')':
                depth -= 1
                if depth == 0:
                    return i + 1
    return len(text)


def discover_schematics(repo_root):
    """Auto-discover all .kicad_sch files in the project root (excluding backups)."""
    return sorted(
        fn for fn in os.listdir(repo_root)
        if fn.endswith('.kicad_sch') and not fn.startswith('~')
    )


def extract_bom_from_schematics(repo_root):
    """Parse placed BOM components directly from KiCad .kicad_sch files (deduplicating multi-unit symbols)."""
    rows = []
    seen_refs = set()
    for fn in discover_schematics(repo_root):
        path = os.path.join(repo_root, fn)
        with open(path, 'r', encoding='utf-8') as f:
            txt = f.read()
        ls_idx = txt.find('\t(lib_symbols')
        body = txt[find_balanced(txt, ls_idx + 1):] if ls_idx != -1 else txt

        pos = 0
        for m in re.finditer(r'\t\(symbol\r?\n', body):
            if m.start() < pos:
                continue
            end = find_balanced(body, m.start() + 1)
            blk = body[m.start():end]
            pos = end

            ref_m = re.search(r'\(reference "([^"]+)"\)', blk) or re.search(r'\(property "Reference" "([^"]+)"', blk)
            ref = ref_m.group(1) if ref_m else ''
            if not ref or ref.startswith('#') or ref in seen_refs:
                continue
            if '(in_bom no)' in blk:
                continue
            seen_refs.add(ref)

            def prop(name):
                pm = re.search(r'\(property "' + re.escape(name) + r'" "((?:[^"\\]|\\.)*)"', blk)
                return pm.group(1).replace('\\"', '"') if pm else ''

            rows.append({
                'ref': ref,
                'value': prop('Value'),
                'footprint': prop('Footprint'),
                'manufacturer': prop('Manufacturer'),
                'mpn': prop('MPN'),
                'lcsc': prop('LCSC').strip(),
                'dnp': '(dnp yes)' in blk,
            })
    return rows


def extract_bom_from_csv(csv_path):
    rows = []
    with open(csv_path, 'r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for r in reader:
            refs = [x.strip() for x in (r.get('Reference') or r.get('Designator') or '').split(',') if x.strip()]
            dnp_val = (r.get('DNP') or '').strip().lower()
            is_dnp = dnp_val not in ('', 'no', 'false', '0')
            for ref in refs:
                rows.append({
                    'ref': ref,
                    'value': (r.get('Value') or r.get('Comment') or '').strip(),
                    'footprint': (r.get('Footprint') or '').strip(),
                    'manufacturer': (r.get('Manufacturer') or '').strip(),
                    'mpn': (r.get('MPN') or '').strip(),
                    'lcsc': (r.get('LCSC') or r.get('LCSC Part #') or r.get('JLCPCB Part #') or '').strip(),
                    'dnp': is_dnp,
                })
    return rows


def query_jlcpcb(code):
    url = f'https://cart.jlcpcb.com/shoppingCart/smtGood/getComponentDetail?componentCode={code}'
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as resp:
        payload = json.loads(resp.read().decode('utf-8'))
    d = payload.get('data')
    if not isinstance(d, dict) or not d.get('componentCode'):
        return None
    lib_raw = (d.get('componentLibraryType') or '').lower()
    lib_type = 'Basic' if lib_raw == 'base' else ('Preferred' if lib_raw == 'preferred' else 'Extended')
    stock = d.get('stockCount')
    return {
        'source': 'JLCPCB',
        'code': d.get('componentCode', code),
        'mpn': d.get('componentModelEn') or '',
        'brand': d.get('componentBrandEn') or '',
        'stock': int(stock) if stock is not None else 0,
        'lib_type': lib_type,
        'url': f'https://www.lcsc.com/product-detail/{code}.html',
    }


def query_lcsc(code):
    for endpoint in (
        f'https://wmsc.lcsc.com/ftps/wm/product/detail?productCode={code}',
        f'https://wmsc.lcsc.com/ftps/internal/product/detail?productCode={code}',
    ):
        try:
            req = urllib.request.Request(endpoint, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=15) as resp:
                payload = json.loads(resp.read().decode('utf-8'))
            r = payload.get('result')
            if isinstance(r, dict) and r.get('productCode'):
                stock = r.get('stockNumber')
                return {
                    'source': 'LCSC',
                    'code': r.get('productCode', code),
                    'mpn': r.get('productModel') or '',
                    'brand': r.get('brandNameEn') or '',
                    'stock': int(stock) if stock is not None else 0,
                    'lib_type': 'LCSC-only',
                    'url': f'https://www.lcsc.com/product-detail/{code}.html',
                }
        except Exception:
            continue
    return None


_STOCK_CACHE = {}


def fetch_stock(code):
    if code in _STOCK_CACHE:
        return _STOCK_CACHE[code]
    for fn in (query_jlcpcb, query_lcsc):
        try:
            res = fn(code)
            if res is not None:
                _STOCK_CACHE[code] = res
                return res
        except Exception:
            continue
    _STOCK_CACHE[code] = None
    return None


def main():
    parser = argparse.ArgumentParser(description='Check live JLCPCB/LCSC stock for a KiCad project BOM.')
    parser.add_argument('--project-dir', help='KiCad project root directory (default: parent of scripts/)')
    parser.add_argument('--bom-csv', help='Optional BOM CSV path (default: auto-discover *.kicad_sch)')
    parser.add_argument('--low-threshold', type=int, default=500, help='Warn when stock < threshold (default: 500)')
    parser.add_argument('--fail-on-oos', action='store_true', help='Exit non-zero if any non-DNP LCSC part has 0 stock')
    parser.add_argument('--summary-file', help='Optional Markdown report output path (also appends to GITHUB_STEP_SUMMARY)')
    args = parser.parse_args()

    repo_root = os.path.abspath(args.project_dir) if args.project_dir else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    rows = extract_bom_from_csv(args.bom_csv) if args.bom_csv else extract_bom_from_schematics(repo_root)

    # Group by (lcsc, value, mpn, dnp)
    grouped = defaultdict(list)
    for r in rows:
        # Skip purely mechanical / PCB-only footprints with no LCSC and no MPN
        if not r['lcsc'] and not r['mpn']:
            continue
        key = (r['lcsc'], r['value'], r['mpn'], r['dnp'])
        grouped[key].append(r['ref'])

    results = []
    oos_items = []
    low_items = []
    no_lcsc_items = []
    api_err_items = []
    basic_count = 0
    extended_count = 0

    for (code, value, mpn, is_dnp), refs in sorted(grouped.items(), key=lambda x: (x[0][3], x[0][0] == '', x[1][0])):
        refs_str = ','.join(sorted(refs))
        qty = len(refs)
        if not code:
            no_lcsc_items.append((refs_str, qty, value, mpn, is_dnp))
            results.append((refs_str, qty, value, mpn, '—', '—', '—', 'ℹ️ Sans code LCSC'))
            continue

        cached = code in _STOCK_CACHE
        info = fetch_stock(code)
        if not cached:
            time.sleep(0.15)  # be polite to public API

        if info is None:
            api_err_items.append((refs_str, code, value))
            results.append((refs_str, qty, value, mpn, f'[{code}](https://www.lcsc.com/product-detail/{code}.html)', '?', '?', '⚠️ API indisponible'))
            continue

        stock = info['stock']
        lib_type = info['lib_type']
        if not is_dnp:
            if lib_type == 'Basic':
                basic_count += 1
            else:
                extended_count += 1

        if is_dnp:
            status = f'⚪ DNP ({stock:,})'
        elif stock == 0:
            status = '🔴 **RUPTURE (0)**'
            oos_items.append((refs_str, code, value, mpn))
        elif stock < args.low_threshold:
            status = f'⚠️ Stock faible ({stock:,})'
            low_items.append((refs_str, code, value, mpn, stock))
        else:
            status = '✅ En stock'

        results.append((
            refs_str,
            qty,
            value,
            info['mpn'] or mpn,
            f'[{code}]({info["url"]})',
            lib_type,
            f'{stock:,}',
            status,
        ))

    total_bom_lines = sum(1 for (_, _, _, dnp) in grouped if not dnp)
    ok_lines = total_bom_lines - len(oos_items) - len(low_items) - len(no_lcsc_items) - len(api_err_items)

    md_lines = [
        '## 📦 Statut BOM & Stock JLCPCB / LCSC',
        '',
        f'- **Lignes BOM actives** : `{total_bom_lines}` (`{basic_count}` Basic · `{extended_count}` Extended/LCSC · `{len(no_lcsc_items)}` sans code LCSC)',
        f'- **Disponibilité** : ✅ `{ok_lines}` en stock · ⚠️ `{len(low_items)}` stock faible (`< {args.low_threshold}`) · 🔴 `{len(oos_items)}` en rupture',
        '',
        '| Réfs | Qté | Valeur | MPN (LCSC/JLCPCB) | LCSC | Type | Stock | Statut |',
        '| :--- | :---: | :--- | :--- | :---: | :---: | :---: | :--- |',
    ]
    for r in results:
        md_lines.append(f'| `{r[0]}` | {r[1]} | `{r[2]}` | `{r[3]}` | {r[4]} | {r[5]} | {r[6]} | {r[7]} |')

    report = '\n'.join(md_lines) + '\n'
    print(report)

    # Emit GitHub Actions annotations when running in CI
    if os.environ.get('GITHUB_ACTIONS') == 'true':
        for refs_str, code, value, mpn in oos_items:
            print(f'::warning title=LCSC Out of Stock ({code})::{refs_str} ({value} / {mpn}) has 0 stock on JLCPCB/LCSC.')
        for refs_str, code, value, mpn, stock in low_items:
            print(f'::warning title=LCSC Low Stock ({code})::{refs_str} ({value} / {mpn}) has only {stock} units left on JLCPCB/LCSC.')
        for refs_str, qty, value, mpn, is_dnp in no_lcsc_items:
            if not is_dnp:
                print(f'::notice title=Missing LCSC Code::{refs_str} ({value} / {mpn}) has no LCSC code (manual sourcing / PCB footprint).')

    if args.summary_file:
        with open(args.summary_file, 'w', encoding='utf-8') as f:
            f.write(report)

    gh_summary = os.environ.get('GITHUB_STEP_SUMMARY')
    if gh_summary:
        with open(gh_summary, 'a', encoding='utf-8') as f:
            f.write('\n' + report)

    if args.fail_on_oos and oos_items:
        sys.exit(1)


if __name__ == '__main__':
    main()
