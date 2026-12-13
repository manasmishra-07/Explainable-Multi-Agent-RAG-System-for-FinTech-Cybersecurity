from backend.app.services.adapters import CICIDSAdapter
from scripts.prepare_paysim import run

if __name__ == '__main__':
    run(CICIDSAdapter(), 'Normalize optional CIC-IDS2017 ML flow CSV')
