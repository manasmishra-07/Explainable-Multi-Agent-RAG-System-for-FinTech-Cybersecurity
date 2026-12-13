"""Explicit, label-free telemetry for post-transaction and network-flow triage."""
import math

PAYMENT_TYPES = ('PAYMENT', 'TRANSFER', 'CASH_OUT', 'CASH_IN', 'DEBIT')
PAYMENT_FIELDS = ('oldbalanceOrg', 'newbalanceOrig', 'oldbalanceDest', 'newbalanceDest')
FLOW_FIELDS = (
    'Destination Port', 'Flow Duration', 'Total Fwd Packets', 'Total Backward Packets',
    'Total Length of Fwd Packets', 'Total Length of Bwd Packets',
    'Fwd Packet Length Max', 'Fwd Packet Length Min', 'Fwd Packet Length Mean', 'Fwd Packet Length Std',
    'Bwd Packet Length Max', 'Bwd Packet Length Min', 'Bwd Packet Length Mean', 'Bwd Packet Length Std',
    'Flow Bytes/s', 'Flow Packets/s', 'Flow IAT Mean', 'Flow IAT Std', 'Flow IAT Max', 'Flow IAT Min',
    'Fwd IAT Total', 'Fwd IAT Mean', 'Bwd IAT Total', 'Bwd IAT Mean',
    'Fwd Packets/s', 'Bwd Packets/s', 'Min Packet Length', 'Max Packet Length',
    'Packet Length Mean', 'Packet Length Std', 'FIN Flag Count', 'SYN Flag Count',
    'RST Flag Count', 'PSH Flag Count', 'ACK Flag Count', 'URG Flag Count',
    'Down/Up Ratio', 'Average Packet Size', 'Init_Win_bytes_forward', 'Init_Win_bytes_backward',
    'Active Mean', 'Active Std', 'Idle Mean', 'Idle Std')


def flow_key(name):
    return 'flow_' + name.lower().replace(' ', '_').replace('/', '_per_')


PAYMENT_KEYS = tuple('payment_'+name for name in PAYMENT_FIELDS) + (
    'payment_origin_residual', 'payment_destination_residual', 'payment_merchant_destination')
FLOW_KEYS = tuple(flow_key(name) for name in FLOW_FIELDS)
OBSERVED_KEYS = set(PAYMENT_KEYS + FLOW_KEYS)


def finite(value):
    try:
        result=float(value)
        return result if math.isfinite(result) else None
    except (TypeError, ValueError):
        return None


def payment_features(row):
    data={'payment_'+name:finite(row.get(name)) for name in PAYMENT_FIELDS}
    amount=finite(row.get('amount'))
    old,new,old_dest,new_dest=(finite(row.get(name)) for name in PAYMENT_FIELDS)
    if None not in (old,new,amount):
        data['payment_origin_residual']=old-amount-new
    if None not in (old_dest,new_dest,amount):
        data['payment_destination_residual']=new_dest-old_dest-amount
    data['payment_merchant_destination']=row.get('nameDest','').startswith('M')
    return {k:v for k,v in data.items() if v is not None}


def flow_features(row):
    return {flow_key(name):value for name in FLOW_FIELDS if (value:=finite(row.get(name))) is not None}


def feature_names(domain):
    return ['amount'] + ['type_'+t for t in PAYMENT_TYPES] + list(PAYMENT_KEYS) if domain=='paysim' else list(FLOW_KEYS)


def vector(domain, event):
    features=event.features if hasattr(event,'features') else event['features']
    if domain=='paysim':
        amount=event.amount if hasattr(event,'amount') else event.get('amount')
        return [amount if amount is not None else float('nan')] + [float(features.get('transaction_type')==t) for t in PAYMENT_TYPES] + [float(features.get(k,float('nan'))) for k in PAYMENT_KEYS]
    return [float(features.get(k,float('nan'))) for k in FLOW_KEYS]
