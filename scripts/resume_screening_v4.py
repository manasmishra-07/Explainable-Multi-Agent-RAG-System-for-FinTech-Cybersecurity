"""Bounded transport recovery for the frozen V4 evaluator (no inference changes)."""
import argparse,json,subprocess,sys,time,re
from backend.app.config.settings import ROOT

def count(folder):
    attempts=folder/'attempts.jsonl'
    return len(list((folder/'cache').glob('*.json')))+(len(attempts.read_text().splitlines()) if attempts.exists() else 0)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--phase',choices=['development','test'],required=True)
    p.add_argument('--max-new-calls',type=int,default=400)
    p.add_argument('--max-restarts',type=int,default=4)
    a=p.parse_args();folder=ROOT/'research/results/v4'/a.phase;folder.mkdir(parents=True,exist_ok=True)
    with (folder/'resume.lock').open('a+b') as lock:
        if sys.platform=='win32':
            import msvcrt
            lock.seek(0);lock.write(b'0');lock.flush();lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        initial=count(folder)
        for attempt in range(a.max_restarts+1):
            remaining=a.max_new_calls-(count(folder)-initial)
            if remaining<=0:print('Request budget reached. Checkpoints preserved.');return
            print('Resume attempt',attempt+1,'remaining budget',remaining,flush=True)
            process=subprocess.Popen([sys.executable,'-u','-m','scripts.evaluate_screening_v4','--phase',a.phase,'--max-new-calls',str(remaining)],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
            tail=[]
            for line in process.stdout:
                tail=(tail+[line])[-100:]
                if line.startswith(('test ','development ','provider ','request ')):print(line,end='',flush=True)
            code=process.wait()
            subprocess.run([sys.executable,'-m','scripts.report_screening_v4'],cwd=ROOT,check=True)
            state=json.loads((folder/'summary.json').read_text())['state']
            print('Evaluation state:',state,flush=True)
            if code==0:return
            error=''.join(tail)
            # LangChain can wrap a 503 without exposing status_code on the exception.
            transient=bool(re.search(r'(?:Error code:|HTTP)\s*(500|502|503|504)',error)) or 'ConnectionError' in error or 'Timeout' in error or 'PermissionError' in error
            if not transient or re.search(r'(?:Error code:|HTTP)\s*(401|403|429)',error):
                print('Stopped: non-transient provider/configuration error; no automatic quota retry.',flush=True);return
            if attempt<a.max_restarts:
                print('Transient transport/provider outage; waiting 30 seconds, preserving successful calls.',flush=True);time.sleep(30)
        print('Bounded retries exhausted; checkpoints preserved.',flush=True)

if __name__=='__main__':main()
