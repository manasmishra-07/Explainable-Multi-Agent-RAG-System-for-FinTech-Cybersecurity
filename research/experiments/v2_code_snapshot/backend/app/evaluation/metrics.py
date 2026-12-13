from collections import Counter


def divide(a, b):
    return a / b if b else 0.


def binary(actual, predicted):
    if len(actual) != len(predicted) or not actual: raise ValueError('Nonempty aligned predictions required')
    counts = Counter((a, p) for a, p in zip(actual, predicted))
    tp, tn = counts['RISKY', 'RISKY'], counts['SAFE', 'SAFE']
    fp, fn = counts['SAFE', 'RISKY'], counts['RISKY', 'SAFE']
    precision, recall = divide(tp, tp+fp), divide(tp, tp+fn)
    return {'accuracy': divide(tp+tn, len(actual)), 'precision': precision, 'recall': recall,
            'f1': divide(2*precision*recall, precision+recall), 'false_positive_rate': divide(fp, fp+tn),
            'confusion_matrix': {'tp': tp, 'tn': tn, 'fp': fp, 'fn': fn}, 'n': len(actual)}


def multiclass(actual, predicted):
    if not actual or len(actual) != len(predicted): raise ValueError('Nonempty aligned predictions required')
    labels = sorted(set(actual) | set(predicted))
    values, matrix = [], {a: {p: 0 for p in labels} for a in labels}
    for a, p in zip(actual, predicted): matrix[a][p] += 1
    for label in labels:
        tp = matrix[label][label]
        precision = divide(tp, sum(matrix[a][label] for a in labels))
        recall = divide(tp, sum(matrix[label].values()))
        values.append((precision, recall, divide(2*precision*recall, precision+recall)))
    return {'accuracy': divide(sum(a == p for a, p in zip(actual, predicted)), len(actual)),
            'macro_precision': sum(v[0] for v in values)/len(values), 'macro_recall': sum(v[1] for v in values)/len(values),
            'macro_f1': sum(v[2] for v in values)/len(values), 'confusion_matrix': matrix, 'labels': labels}


def set_metrics(expected, identified):
    expected, identified = set(expected), set(identified)
    precision, recall = divide(len(expected & identified), len(identified)), divide(len(expected & identified), len(expected))
    return {'precision': precision, 'recall': recall, 'f1': divide(2*precision*recall, precision+recall)}


def retrieval_metrics(queries, rankings, k=5):
    values = []
    for query, ranking in zip(queries, rankings):
        expected = set(query['relevant_ids'])
        hits = [i+1 for i, doc in enumerate(ranking[:k]) if doc in expected]
        values.append((float(bool(hits)), divide(len(set(ranking[:k]) & expected), len(expected)), 1/hits[0] if hits else 0.))
    return {'hit_at_k': sum(v[0] for v in values)/len(values), 'recall_at_k': sum(v[1] for v in values)/len(values), 'mrr_at_k': sum(v[2] for v in values)/len(values), 'k': k, 'queries': len(values)}
