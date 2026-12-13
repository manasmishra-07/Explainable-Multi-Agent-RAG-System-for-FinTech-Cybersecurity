import time
import uvicorn
from scripts.seed_database import seed

if __name__ == '__main__':
    for attempt in range(12):
        try:
            seed()
            break
        except Exception:
            if attempt == 11: raise
            time.sleep(3)
    uvicorn.run('backend.app.main:app', host='0.0.0.0', port=8000, workers=1)
