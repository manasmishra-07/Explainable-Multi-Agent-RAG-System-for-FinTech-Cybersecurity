# Knowledge, retrieval and provenance

Eight fictional playbooks, seven policies, 40 historical references and system notes
are loaded as LangChain Documents. Section headings drive chunk boundaries; long
sections use 1,800-character windows with 200-character overlap. Stable chunk IDs and
UUIDs support reproducible indexing. Content hashes select a new Qdrant collection
when the corpus changes, preventing stale chunks from silently surviving an update.
Old collections are retained; administrators may remove them after preserving runs.

The official MITRE importer accepts a local STIX bundle or downloads from MITRE.
It skips revoked/deprecated techniques and extracts relevant descriptions, tactics,
platforms, available detection text and mitigation relationships. NIST extraction
keeps relevant incident-management/analysis/mitigation/recovery pages, recording
physical PDF page numbers, revision, source URL and SHA-256. Review page boundaries
when revising this importer; table extraction can lose layout.

Payloads preserve source_id, source_type, title, section, document_version, chunk_id,
and available incident/playbook/technique IDs, URL and page. Search supports source-type
filters and deduplicates document IDs. Similarity is not a probability or claim verifier.

`EMBEDDING_PROVIDER=local` uses deterministic hashed token counts with cosine search.
It is a lexical offline demo, not a semantic model. `openai` uses configured LangChain
OpenAIEmbeddings for real semantic retrieval. Collections isolate embedding identities.
No reranking/hybrid implementation is claimed. The ten qrels are a small authored
retrieval diagnostic, not an independent external benchmark.

Investigation evidence uses explicit source quotas: two playbooks, one policy,
two historical references, one MITRE source, one NIST source and one system source.
Each category is independently ranked; missing categories are not invented. Source
restrictions in ablations are applied before retrieval. This prevents repeated
historical narratives from crowding out response guidance. Both RAG-only and the
multi-agent workflow use the same quota policy. Generic knowledge search and its
Hit@5 diagnostic remain a global ranking, separate from this evidence-package policy.
Reopening an unchanged, completely indexed corpus does not recompute embeddings.

Keep external copyright/license information with official sources. The fictional
documents are project-authored and explicitly labeled; they do not represent real
FinTech incidents. Knowledge files never authorize actions or override system prompts.
