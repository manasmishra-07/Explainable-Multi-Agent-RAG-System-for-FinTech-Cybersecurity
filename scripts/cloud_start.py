"""Single-instance free hosting entrypoints; no synthetic incident seeding.

The event outbox runs with the Django web service. When a free host sleeps,
delivery pauses; persisted pending events resume on the next wake-up.
"""
import os
import signal
import subprocess
import sys
import time


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else 'soc'
    port = str(int(os.environ.get('PORT', '8000')))
    if mode == 'soc':
        # Neon supplies postgresql://; this project installs psycopg 3.
        url = os.environ.get('DATABASE_URL', '')
        if url.startswith(('postgres://', 'postgresql://')):
            os.environ['DATABASE_URL'] = 'postgresql+psycopg://' + url.split('://', 1)[1]
        os.execvp(sys.executable, [sys.executable, '-m', 'uvicorn', 'backend.app.main:app', '--host', '0.0.0.0', '--port', port, '--workers', '1'])
    if mode != 'django':
        raise SystemExit('Expected soc or django')
    manage = [sys.executable, 'finpay_backend/manage.py']
    for command in (['migrate', '--noinput'], ['collectstatic', '--noinput'], ['provision_deployment']):
        subprocess.run(manage + command, check=True)
    children = []

    def stop(*_):
        for child in children:
            if child.poll() is None:
                child.terminate()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    try:
        children.append(subprocess.Popen([sys.executable, '-m', 'gunicorn', 'finpay_backend.config.wsgi:application', '--bind', '0.0.0.0:' + port, '--workers', '1', '--threads', '2', '--timeout', '90']))
        children.append(subprocess.Popen(manage + ['deliver_events', '--watch']))
        while all(child.poll() is None for child in children):
            time.sleep(1)
        # Fail the service if either process exits: never silently lose delivery.
        raise SystemExit(1)
    finally:
        stop()
        for child in children:
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


if __name__ == '__main__':
    main()
