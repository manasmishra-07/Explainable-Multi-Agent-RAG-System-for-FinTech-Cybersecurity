from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.db import OperationalError
from django.test import SimpleTestCase


class DeliveryRecoveryTests(SimpleTestCase):
    module = 'finpay_backend.core.management.commands.deliver_events'

    def test_watch_reconnects_and_delivers_after_database_outage(self):
        with patch(self.module + '.deliver_pending', side_effect=[OperationalError('offline'), {'delivered': 1}]) as deliver, patch(self.module + '.connections.close_all') as close, patch(self.module + '.close_old_connections'), patch(self.module + '.time.sleep', side_effect=[None, KeyboardInterrupt]) as sleep:
            output, errors = StringIO(), StringIO()
            with self.assertRaises(KeyboardInterrupt):
                call_command('deliver_events', watch=True, stdout=output, stderr=errors)
            self.assertEqual(deliver.call_count, 2)
            close.assert_called_once()
            self.assertEqual([call.args[0] for call in sleep.call_args_list], [5, 2])
            self.assertIn("'delivered': 1", output.getvalue())
            self.assertIn('pending events retained', errors.getvalue())

    def test_one_shot_propagates_database_error(self):
        with patch(self.module + '.deliver_pending', side_effect=OperationalError('offline')), patch(self.module + '.close_old_connections'):
            with self.assertRaises(OperationalError):
                call_command('deliver_events')
