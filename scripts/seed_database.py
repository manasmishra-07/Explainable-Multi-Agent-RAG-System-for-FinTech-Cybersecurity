from backend.app.config.settings import Settings, ROOT
from backend.app.database.models import connect
from backend.app.rag.retriever import KnowledgeIndex, load_documents
from backend.app.services.soc import SOCService
from scripts.generate_finpay_data import write_dataset
from scripts.generate_playbooks import generate as playbooks
from scripts.generate_incidents import generate as incidents


def seed():
    settings = Settings()
    if not (ROOT / 'data/playbooks/account_takeover.md').exists(): playbooks()
    if not (ROOT / 'data/incidents/HIST-001.md').exists(): incidents()
    _, events, _ = write_dataset(ROOT / 'data/generated')
    engine, sessions = connect(settings.database_url)
    index = KnowledgeIndex(settings)
    try:
        index.index(load_documents())
        service = SOCService(settings, sessions, index)
        groups = {}
        for event in events: groups.setdefault(event.scenario_id, []).append(event)
        count = 0
        for batch in groups.values(): count += len(service.ingest(batch)['incident_ids'])
        print(f'Seeded {len(events)} events, created {count} incidents')
    finally:
        index.close()
        engine.dispose()


if __name__ == '__main__': seed()
