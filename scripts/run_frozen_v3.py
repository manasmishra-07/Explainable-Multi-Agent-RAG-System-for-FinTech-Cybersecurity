"""Storage-only recovery adapter for the frozen V3 evaluation.

OneDrive/antivirus/readers can briefly deny atomic Windows rename. Retry ONLY
PermissionError, preserving the temporary and existing files. No inference,
prompt, dataset, metric, or request-cache identity changes are made.
"""
import os
import time
from unittest.mock import patch


def retry_replace(original, source, destination, *args, **kwargs):
    for attempt in range(10):
        try:
            return original(source,destination,*args,**kwargs)
        except PermissionError:
            if attempt==9:raise
            time.sleep(min(.2*(2**attempt),2))


def main():
    from scripts.evaluate_v3 import main as evaluate
    original=os.replace
    with patch('os.replace',side_effect=lambda *a,**kw:retry_replace(original,*a,**kw)):
        evaluate()


if __name__=='__main__':main()
