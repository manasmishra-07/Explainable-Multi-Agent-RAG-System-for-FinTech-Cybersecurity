import csv
import pytest
from backend.app.services.adapters import PaySimAdapter, CICIDSAdapter


def test_paysim_no_future_baseline_or_label_leak(tmp_path):
    path = tmp_path / 'sample.csv'
    fields = sorted(PaySimAdapter.required)
    with path.open('w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for step, amount, label in [(1, 100, 0), (2, 900, 1)]:
            writer.writerow({**dict.fromkeys(fields, 0), 'step': step, 'amount': amount, 'nameOrig': 'A', 'nameDest': 'B', 'type': 'TRANSFER', 'isFraud': label})
    adapter = PaySimAdapter()
    rows = list(adapter.read(path))
    assert 'normal_transaction_mean' not in rows[0].features
    assert rows[1].features['normal_transaction_mean'] == 100
    assert rows[1].ground_truth == 'RISKY'
    assert 'isFraud' not in rows[1].features
    assert adapter.stats['fraud'] == 1


def test_missing_columns_rejected(tmp_path):
    path = tmp_path / 'bad.csv'
    path.write_text('step,amount\n1,1\n')
    with pytest.raises(ValueError, match='Missing'):
        list(PaySimAdapter().read(path))


def test_cic_does_not_leak_label(tmp_path):
    path = tmp_path / 'flow.csv'
    path.write_text(' Destination Port, Flow Duration, Flow Packets/s, Label\n443,100,Infinity,DDoS\n')
    row = list(CICIDSAdapter().read(path))[0]
    assert row.ground_truth == 'RISKY'
    assert 'packets_per_second' not in row.features
    assert 'DDoS' not in str(row.observed())
