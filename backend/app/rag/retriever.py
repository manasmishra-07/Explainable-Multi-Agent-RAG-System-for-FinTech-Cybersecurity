import hashlib
import json
import math
import re
import uuid
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from qdrant_client import QdrantClient, models
from backend.app.config.settings import ROOT


class LexicalEmbeddings(Embeddings):
    """Deterministic hashed token counts: an offline lexical baseline, NOT semantic."""
    size = 768

    def embed_query(self, text):
        vector = [0.] * self.size
        for token in re.findall(r'[a-z0-9]+', text.lower().replace('_', ' ')):
            if len(token) > 2:
                index = int(hashlib.sha256(token.encode()).hexdigest()[:8], 16) % self.size
                vector[index] += 1
        norm = math.sqrt(sum(v*v for v in vector)) or 1
        return [v / norm for v in vector]

    def embed_documents(self, texts):
        return [self.embed_query(text) for text in texts]


def load_documents(root=ROOT / 'data'):
    documents = []
    for folder, source_type in [('playbooks', 'PLAYBOOK'), ('policies', 'POLICY'), ('incidents', 'HISTORY'), ('knowledge', 'SYSTEM'), ('threat_knowledge', 'THREAT_NOTE')]:
        for path in sorted((root / folder).glob('*.md')):
            text = path.read_text(encoding='utf-8')
            documents.append({'source_id': path.stem, 'source_type': source_type, 'title': text.splitlines()[0].lstrip('# '), 'text': text, 'document_version': '1.0', 'incident_id': path.stem if source_type == 'HISTORY' else None, 'playbook_id': path.stem if source_type == 'PLAYBOOK' else None})
    for folder in ('mitre', 'nist'):
        path = root / folder / 'documents.jsonl'
        if path.exists():
            documents.extend(json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line)
    return documents


def chunks(records):
    result = []
    for record in records:
        sections = re.split(r'(?m)^## ', record['text'])
        for index, section in enumerate(sections):
            heading = section.splitlines()[0].lstrip('# ') if section else 'Overview'
            for offset in range(0, len(section), 1600):
                content = section[offset:offset + 1800]
                if not content.strip(): continue
                if content.lstrip().startswith('# ') and not '\n'.join(content.splitlines()[1:]).strip(): continue
                metadata = {k: v for k, v in record.items() if k != 'text'}
                metadata.update(section=heading, chunk_id=f"{record['source_id']}:{index}:{offset}")
                result.append(Document(page_content=record['title'] + '\n' + content, metadata=metadata))
    return result


class KnowledgeIndex:
    def __init__(self, settings, memory=False):
        self.mode = 'semantic' if settings.embedding_provider != 'local' else 'lexical-demo'
        if settings.embedding_provider in ('openai', 'gemini'):
            from langchain_openai import OpenAIEmbeddings
            gemini = settings.embedding_provider == 'gemini'
            key = settings.gemini_api_key if gemini else settings.openai_api_key
            model = settings.gemini_embedding_model if gemini else settings.openai_embedding_model
            if not key.get_secret_value():
                raise ValueError('Semantic embeddings require the selected provider API key')
            options = dict(model=model, api_key=key.get_secret_value(), request_timeout=60, max_retries=1)
            if gemini:
                # Gemini expects strings, not OpenAI token-ID arrays from tiktoken.
                options.update(base_url='https://generativelanguage.googleapis.com/v1beta/openai/', check_embedding_ctx_length=False, chunk_size=16)
            else:
                options.update(base_url='https://api.openai.com/v1/')
            self.embeddings = OpenAIEmbeddings(**options)
            identity = f'{settings.embedding_provider}:{model}'
        else:
            self.embeddings = LexicalEmbeddings()
            identity = 'lexical-v1'
        self.collection = 'finpay-' + hashlib.sha256(identity.encode()).hexdigest()[:12]
        self.client = QdrantClient(':memory:') if memory else QdrantClient(url=settings.qdrant_url, api_key=settings.qdrant_api_key.get_secret_value() or None, timeout=30) if settings.qdrant_url else QdrantClient(path=settings.qdrant_path)

    def index(self, records):
        documents = chunks(records)
        if not documents: return 0
        # Versioned content collection prevents stale chunks after corpus changes.
        digest = hashlib.sha256(json.dumps(records, sort_keys=True).encode()).hexdigest()[:12]
        self.collection = self.collection.split('-corpus-')[0] + '-corpus-' + digest
        # A completed content-addressed collection is immutable. Do not pay to embed
        # the same corpus again on every API restart.
        if self.client.collection_exists(self.collection):
            if self.client.count(self.collection, exact=True).count == len(documents):
                return len(documents)
        vectors = self.embeddings.embed_documents([d.page_content for d in documents])
        if not self.client.collection_exists(self.collection):
            self.client.create_collection(self.collection, vectors_config=models.VectorParams(size=len(vectors[0]), distance=models.Distance.COSINE))
        points = [models.PointStruct(id=str(uuid.uuid5(uuid.NAMESPACE_URL, d.metadata['chunk_id'])), vector=v, payload={**d.metadata, 'text': d.page_content}) for d, v in zip(documents, vectors)]
        for offset in range(0, len(points), 128):
            self.client.upsert(self.collection, points=points[offset:offset + 128])
        return len(points)

    def search(self, query, limit=6, source_types=None, source_ids=None, distinct_sources=True):
        if not self.client.collection_exists(self.collection): return []
        conditions = []
        if source_types:
            conditions.append(models.FieldCondition(key='source_type', match=models.MatchAny(any=source_types)))
        if source_ids:
            conditions.append(models.FieldCondition(key='source_id', match=models.MatchAny(any=source_ids)))
        filter_ = models.Filter(must=conditions) if conditions else None
        points = self.client.query_points(collection_name=self.collection, query=self.embeddings.embed_query(query), query_filter=filter_, limit=min(100, limit * 5)).points
        seen, result = set(), []
        for point in points:
            if distinct_sources and point.payload['source_id'] in seen: continue
            seen.add(point.payload['source_id'])
            result.append({**point.payload, 'relevance': round(point.score, 4), 'retrieval_mode': self.mode})
            if len(result) >= limit: break
        return result

    def close(self):
        self.client.close()

    def evidence_package(self, query, source_types=None):
        """Reserve source roles so similar historical reports cannot crowd out guidance.

        Similarity still ranks candidates within each allowed role. Missing sources
        remain missing; inclusion is context, not evidence of an observed technique.
        """
        quotas = {'PLAYBOOK': 2, 'POLICY': 1, 'HISTORY': 2, 'MITRE': 1, 'NIST': 1, 'SYSTEM': 1}
        if source_types is not None:
            quotas = {kind: count for kind, count in quotas.items() if kind in source_types}
        result = []
        for kind, count in quotas.items():
            role_query = query + (' analyst verification response actions' if kind in ('PLAYBOOK', 'NIST') else '')
            result.extend(self.search(role_query, count, [kind]))
        return result
