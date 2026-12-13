"""Resume the frozen evaluator after transient transport failures, never quota errors.

Runs sequentially under a process lock; preserves the original evaluation manifest.
The request budget covers successful cached calls and recorded failed attempts
across bounded restarts. Do not run alongside evaluate_v3 directly.
"""
import argparse
import json
import subprocess
import sys
import time
from backend.app.config.settings import ROOT


def request_count(root):
    cached=len(list((root/'request_cache').glob('*.json')))
    path=root/'api_attempts.jsonl'
    failures=len(path.read_text().splitlines()) if path.exists() else 0
    return cached+failures


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--max-new-calls',type=int,default=500)
    parser.add_argument('--max-restarts',type=int,default=3)
    args=parser.parse_args()
    root=ROOT/'research/results/v3';root.mkdir(parents=True,exist_ok=True)
    with (root/'resume.lock').open('a+b') as lock:
        if sys.platform=='win32':
            import msvcrt
            lock.seek(0);lock.write(b'0');lock.flush();lock.seek(0)
            msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        initial=request_count(root)
        for attempt in range(args.max_restarts+1):
            remaining=args.max_new_calls-(request_count(root)-initial)
            if remaining<=0:break
            print(f'Resume attempt {attempt+1}; remaining request budget {remaining}',flush=True)
            result=subprocess.run([sys.executable,'-u','-m','scripts.run_frozen_v3','--max-new-calls',str(remaining)],cwd=ROOT)
            subprocess.run([sys.executable,'-m','scripts.report_v3'],cwd=ROOT,check=True)
            state=json.loads((root/'summary.json').read_text())['state']
            if result.returncode==0 or not any(word in state for word in ('ConnectionError','Timeout','APIError','PermissionError')):
                print('Evaluation state:',state,flush=True);return
            if attempt<args.max_restarts:
                print('Transient failure; retrying saved checkpoints in 30 seconds.',flush=True)
                time.sleep(30)
        print('Bounded resume finished. Inspect research/results/v3/summary.json.',flush=True)


if __name__=='__main__':main()
