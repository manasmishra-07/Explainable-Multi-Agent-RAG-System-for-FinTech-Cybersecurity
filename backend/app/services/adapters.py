"""Streaming CSV adapters; benchmark labels are never input features."""
import csv
import hashlib
import math
from collections import Counter, defaultdict, deque
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Protocol, Iterator
from backend.app.schemas.events import SecurityEvent
from backend.app.detection.domain_features import payment_features, flow_features


class Adapter(Protocol):
    def read(self, path: Path) -> Iterator[SecurityEvent]: ...


def number(value, default=None):
    try:
        value = float(value)
        return value if math.isfinite(value) else default
    except (ValueError, TypeError):
        return default


class PaySimAdapter:
    required = {'step', 'type', 'amount', 'nameOrig', 'oldbalanceOrg', 'newbalanceOrig', 'nameDest', 'oldbalanceDest', 'newbalanceDest', 'isFraud', 'isFlaggedFraud'}

    def __init__(self):
        self.stats = Counter()

    def read(self, path):
        self.stats.clear()
        history, recipients, recent = defaultdict(lambda: [0., 0]), defaultdict(set), defaultdict(deque)
        previous_step = -1
        with Path(path).open('rb') as source:
            namespace = hashlib.file_digest(source, 'sha256').hexdigest()[:12]
        with Path(path).open(encoding='utf-8-sig', newline='') as handle:
            reader = csv.DictReader(handle)
            missing = self.required - set(reader.fieldnames or [])
            if missing:
                raise ValueError(f'Missing PaySim columns: {sorted(missing)}')
            for index, row in enumerate(reader):
                self.stats['rows'] += 1
                amount, step = number(row['amount']), number(row['step'])
                label = row['isFraud'].strip()
                if amount is None or amount < 0 or step is None or step < 0 or not row['nameOrig'] or not row['nameDest'] or label not in ('0', '1'):
                    self.stats['rejected'] += 1
                    continue
                if step < previous_step:
                    raise ValueError('PaySim input must be sorted by step to prevent future-data leakage')
                previous_step = step
                uid, dest = row['nameOrig'], row['nameDest']
                total, count = history[uid]
                mean = total / count if count else None
                queue = recent[uid]
                while queue and queue[0] < step - 1:
                    queue.popleft()
                features = {'transaction_type': row['type'], 'transaction_velocity': len(queue) + 1, 'is_new_beneficiary': dest not in recipients[uid]}
                features.update(payment_features(row))
                if mean is not None:
                    features.update(normal_transaction_mean=mean, amount_vs_normal_ratio=amount / mean if mean else 0)
                for target, old, new in [('origin_balance_change', 'oldbalanceOrg', 'newbalanceOrig'), ('destination_balance_change', 'oldbalanceDest', 'newbalanceDest')]:
                    a, b = number(row[old]), number(row[new])
                    if a is not None and b is not None:
                        features[target] = b - a
                    else:
                        self.stats['missing_balance_pairs'] += 1
                self.stats['fraud' if label == '1' else 'benign'] += 1
                yield SecurityEvent(event_id=f'PAYSIM-{namespace}-{index}', timestamp=datetime(2020, 1, 1, tzinfo=timezone.utc) + timedelta(hours=step), source='PAYSIM', event_type=row['type'], user_id=uid, amount=amount, transaction_id=f'PAYSIM-{namespace}-{index}', features=features, ground_truth='RISKY' if label == '1' else 'SAFE')
                history[uid] = [total + amount, count + 1]
                recipients[uid].add(dest)
                queue.append(step)


class CICIDSAdapter:
    """ML CSVs lack reliable identity/time. Assign independent flow identities."""
    def __init__(self):
        self.stats = Counter()

    def read(self, path):
        self.stats.clear()
        with Path(path).open('rb') as source:
            namespace = hashlib.file_digest(source, 'sha256').hexdigest()[:12]
        with Path(path).open(encoding='utf-8-sig', errors='replace', newline='') as handle:
            reader = csv.DictReader(handle)
            columns = {c.strip() for c in reader.fieldnames or []}
            if not {'Label', 'Flow Duration', 'Destination Port'} <= columns:
                raise ValueError('CIC-IDS CSV requires Label, Flow Duration, Destination Port')
            for index, raw in enumerate(reader):
                row = {k.strip(): v for k, v in raw.items() if k is not None}
                duration = number(row['Flow Duration'])
                rate = number(row.get('Flow Packets/s'))
                port = number(row['Destination Port'])
                if duration is None or duration < 0 or port is None:
                    self.stats['rejected'] += 1
                    continue
                label = row['Label'].strip()
                if not label:
                    self.stats['rejected'] += 1
                    continue
                self.stats[label] += 1
                features = {'flow_duration': duration, 'destination_port': int(port)}
                features.update(flow_features(row))
                if rate is not None and rate >= 0:
                    features['packets_per_second'] = rate
                # Explicit synthetic ordering timestamp; never correlates to FinPay customers.
                yield SecurityEvent(event_id=f'CIC-{namespace}-{index}', timestamp=datetime(2017, 7, 3, tzinfo=timezone.utc) + timedelta(seconds=index), source='CIC_IDS', event_type='NETWORK_FLOW', user_id=f'FLOW-{namespace}-{index}', features=features, ground_truth='SAFE' if label.upper() == 'BENIGN' else 'RISKY')
