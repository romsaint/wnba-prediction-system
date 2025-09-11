#!/usr/bin/env python3
import json, glob, os, pathlib

def main():
    files = sorted(glob.glob('reports/validation/enhanced_run_summary_*.json'))
    if not files:
        print('No integrity JSON found')
        return 1
    latest = files[-1]
    with open(latest, 'r', encoding='utf-8') as f:
        data = json.load(f)

    md_lines = []
    md_lines.append('## Enhanced Run Summary')
    md_lines.append('')
    md_lines.append(f"- Timestamp: {data.get('run_timestamp','?')}")
    md_lines.append('')
    md_lines.append('### Data Files')
    for name, info in data.get('data_files', {}).items():
        status = 'PASS' if (info.get('exists') and info.get('schema_ok')) else 'FAIL'
        sha = (info.get('sha256') or '')[:12]
        note = info.get('notes','')
        size = info.get('size')
        md_lines.append(f"- {name}: {status} ({note}) size={size} sha256={sha}")

    md_lines.append('')
    md_lines.append('### Upcoming Reports')
    md_lines.append(f"Total matches: {len(data.get('upcoming_reports', []))}")
    for match in data.get('upcoming_reports', []):
        n = pathlib.Path(match.get('match_dir','')).name
        files_ok = sum(1 for v in match.get('files', {}).values() if v.get('exists'))
        total = len(match.get('files', {}))
        md_lines.append(f"- {n}: {files_ok}/{total} files present")

    logs = data.get('log_analysis', {})
    md_lines.append('')
    md_lines.append('### Logs')
    md_lines.append(f"Errors: {logs.get('total_errors',0)} | Warnings: {logs.get('total_warnings',0)}")
    for path, info in logs.get('files', {}).items():
        md_lines.append(f"- {path}: errors={info.get('errors',0)} warnings={info.get('warnings',0)}")

    md_lines.append('')
    md_lines.append('### Status')
    md_lines.append(data.get('status','UNKNOWN'))

    md_path = latest.replace('.json', '.md')
    with open(md_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(md_lines))
    print(md_path)
    return 0

if __name__ == '__main__':
    raise SystemExit(main())



