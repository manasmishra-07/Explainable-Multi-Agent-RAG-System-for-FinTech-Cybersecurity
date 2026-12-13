import argparse
import json
from pathlib import Path
from backend.app.services.adapters import PaySimAdapter


def run(adapter, description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument('input', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix('.partial')
    try:
        with temporary.open('w', encoding='utf-8') as handle:
            for event in adapter.read(args.input):
                handle.write(event.model_dump_json() + '\n')
        temporary.replace(args.output)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    args.output.with_suffix('.stats.json').write_text(json.dumps(dict(adapter.stats), indent=2))
    print(dict(adapter.stats))


if __name__ == '__main__':
    run(PaySimAdapter(), 'Normalize PaySim transactions in step order')
