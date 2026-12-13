import time
from django.core.management.base import BaseCommand
from django.db import OperationalError, InterfaceError, close_old_connections, connections
from finpay_backend.core.events import deliver_pending

class Command(BaseCommand):
    help='Deliver persisted security events; --watch retries until interrupted.'
    def add_arguments(self, parser):parser.add_argument('--watch',action='store_true')
    def handle(self,*args,**options):
        while True:
            close_old_connections()
            try:
                result=deliver_pending()
            except (OperationalError, InterfaceError):
                if not options['watch']:
                    raise
                connections.close_all()
                self.stderr.write('Database unavailable; pending events retained. Retrying in 5 seconds.')
                time.sleep(5)
                continue
            if result.get('delivered') or not options['watch']:self.stdout.write(str(result))
            if not options['watch']:break
            time.sleep(2)
