"""Create an allowlisted deployment tree, excluding local credentials and raw data."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]


def package(destination):
    destination = Path(destination).resolve()
    if destination.exists():
        raise ValueError('Use a new output directory; existing files are never removed')
    files = set()
    allowed = {'.py', '.txt', '.lock', '.ts', '.tsx', '.js', '.mjs', '.json', '.html', '.css', '.svg', '.png', '.ico', '.woff', '.woff2', '.yaml', '.yml'}
    excluded = {'node_modules', 'dist', '__pycache__', '.pytest_cache', '.git', 'staticfiles'}
    for folder in ('backend', 'finpay_backend', 'frontend', 'finpay_frontend', 'scripts', 'config', 'deploy'):
        for path in (ROOT / folder).rglob('*'):
            relative = path.relative_to(ROOT)
            if not path.is_file() or any(part in excluded for part in relative.parts):
                continue
            if path.name.startswith('.env') or path.name.endswith('.tsbuildinfo'):
                continue
            if path.suffix in allowed or path.name.startswith('Dockerfile'):
                files.add(path)
    for folder in ('playbooks', 'policies', 'incidents', 'knowledge', 'threat_knowledge'):
        files.update((ROOT / 'data' / folder).glob('*.md'))
    for folder in ('mitre', 'nist'):
        files.add(ROOT / 'data' / folder / 'documents.jsonl')
    for version in ('v2', 'v3'):
        for domain in ('paysim', 'cicids2017'):
            for name in ('model.joblib', 'protocol.json', 'benchmark.json', 'test_metrics.json'):
                path = ROOT / 'research/models' / version / domain / name
                if path.exists():
                    files.add(path)
    for pattern in ('**/summary.json', 'summary.json', 'detection_results.json', 'rag_results.json', 'architecture_comparison.json'):
        files.update((ROOT / 'research/results').glob(pattern))
    for name in ('render.yaml', '.dockerignore', 'docs/free-cloud-deployment.md'):
        files.add(ROOT / name)
    missing = [str(path.relative_to(ROOT)) for path in files if not path.is_file()]
    if missing:
        raise ValueError('Required artifact missing: ' + ', '.join(missing))
    destination.mkdir(parents=True)
    manifest = []
    for path in sorted(files):
        relative = path.relative_to(ROOT)
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        manifest.append({'path': relative.as_posix(), 'bytes': path.stat().st_size,
                         'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
    (destination / 'deployment-manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    (destination / '.gitignore').write_text('.env*\n__pycache__/\nnode_modules/\ndist/\n*.db*\n*.sqlite3*\n', encoding='utf-8')
    print(f'Prepared {len(files)} files, {sum(row["bytes"] for row in manifest):,} bytes at {destination}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('destination')
    package(parser.parse_args().destination)
