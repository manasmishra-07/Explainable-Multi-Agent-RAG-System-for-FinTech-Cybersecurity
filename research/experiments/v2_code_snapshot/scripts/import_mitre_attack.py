import argparse
import hashlib
import json
from pathlib import Path
import httpx
from backend.app.config.settings import ROOT

URL = 'https://raw.githubusercontent.com/mitre/cti/master/enterprise-attack/enterprise-attack.json'
RELEVANT = {'T1110', 'T1110.001', 'T1110.003', 'T1110.004', 'T1078', 'T1539', 'T1550.001', 'T1213', 'T1530', 'T1567'}


def prepare(path, output=ROOT / 'data/mitre'):
    raw = Path(path).read_bytes()
    objects = json.loads(raw)['objects']
    by_id = {obj['id']: obj for obj in objects}
    output.mkdir(parents=True, exist_ok=True)
    docs = []
    for obj in objects:
        if obj.get('type') != 'attack-pattern' or obj.get('revoked') or obj.get('x_mitre_deprecated'): continue
        ref = next((r for r in obj.get('external_references', []) if r.get('source_name') == 'mitre-attack'), {})
        tid = ref.get('external_id')
        if tid not in RELEVANT: continue
        relationships = [r for r in objects if r.get('type') == 'relationship' and r.get('target_ref') == obj['id'] and r.get('relationship_type') == 'mitigates' and not r.get('revoked')]
        mitigation = '\n'.join(by_id.get(r['source_ref'], {}).get('description', '') for r in relationships)
        text = f"# {tid}: {obj['name']}\n\n## Description\n{obj.get('description', '')}\n\n## Detection\n{obj.get('x_mitre_detection', 'No detection text in this STIX object.')}\n\n## Mitigations\n{mitigation}"
        docs.append({'source_id': tid, 'source_type': 'MITRE', 'title': f"{tid}: {obj['name']}", 'text': text, 'url': ref.get('url'), 'document_version': obj.get('modified'), 'mitre_technique_id': tid, 'platform': obj.get('x_mitre_platforms', []), 'tactic': [p['phase_name'] for p in obj.get('kill_chain_phases', [])], 'relationships': [r['id'] for r in relationships], 'sha256': hashlib.sha256(raw).hexdigest()})
    (output / 'documents.jsonl').write_text('\n'.join(json.dumps(d) for d in docs) + '\n', encoding='utf-8')
    return len(docs)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', type=Path)
    parser.add_argument('--download', action='store_true')
    args = parser.parse_args()
    path = args.input or ROOT / 'data/mitre/enterprise-attack.json'
    if args.download:
        path.parent.mkdir(parents=True, exist_ok=True)
        response = httpx.get(URL, timeout=120, follow_redirects=True)
        response.raise_for_status()
        path.write_bytes(response.content)
    print(f'Imported {prepare(path)} official MITRE technique documents')
