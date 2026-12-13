import argparse
import hashlib
import json
from pathlib import Path
import httpx
from pypdf import PdfReader
from backend.app.config.settings import ROOT

URL = 'https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-61r3.pdf'


def prepare(path, output=ROOT / 'data/nist'):
    reader = PdfReader(path)
    sha = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    docs = []
    for page_number, page in enumerate(reader.pages, 1):
        text = page.extract_text() or ''
        # Keep relevant response/analysis material, excluding front matter and references.
        if page_number < 8 or not any(term in text.lower() for term in ('incident analysis', 'incident management', 'incident mitigation', 'incident recovery', 'rs.an', 'rs.ma', 'rs.mi', 'rc.rp')):
            continue
        docs.append({'source_id': f'NIST-61r3-p{page_number}', 'source_type': 'NIST', 'title': f'SP 800-61 Rev. 3 - PDF page {page_number}', 'section': 'Incident response profile (page extraction)', 'page': page_number, 'document_version': 'Rev. 3, April 2025', 'url': URL + f'#page={page_number}', 'text': text, 'sha256': sha})
    output.mkdir(parents=True, exist_ok=True)
    (output / 'documents.jsonl').write_text('\n'.join(json.dumps(d) for d in docs) + '\n', encoding='utf-8')
    return len(docs)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', type=Path)
    parser.add_argument('--download', action='store_true')
    args = parser.parse_args()
    path = args.input or ROOT / 'data/nist/NIST.SP.800-61r3.pdf'
    if args.download:
        path.parent.mkdir(parents=True, exist_ok=True)
        response = httpx.get(URL, timeout=120, follow_redirects=True)
        response.raise_for_status()
        path.write_bytes(response.content)
    print(f'Imported {prepare(path)} relevant official NIST pages')
