"""Static manifest check; deliberately does not claim Docker runtime success."""
import json
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]

if __name__ == '__main__':
    config = yaml.safe_load((ROOT/'docker-compose.yml').read_text())
    assert set(config['services']) == {'postgres','qdrant','backend','frontend'}
    for name, service in config['services'].items():
        assert service.get('healthcheck'), f'{name} missing health check'
    assert 'postgres_data' in config['volumes'] and 'qdrant_data' in config['volumes']
    assert (ROOT/'frontend/package-lock.json').exists()
    assert (ROOT/'backend/requirements.lock').exists()
    assert (ROOT/'data/mitre/documents.jsonl').exists()
    assert (ROOT/'data/nist/documents.jsonl').exists()
    print('Static configuration checks passed. Docker images and runtime remain unverified.')
