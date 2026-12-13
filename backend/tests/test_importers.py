import json
from scripts.import_mitre_attack import prepare


def test_stix_skips_revoked_and_preserves_relationship(tmp_path):
    path = tmp_path/'bundle.json'
    technique = {'id':'attack-pattern--one','type':'attack-pattern','name':'Brute Force','description':'Repeated authentication attempts.','external_references':[{'source_name':'mitre-attack','external_id':'T1110','url':'https://attack.mitre.org/techniques/T1110/'}]}
    path.write_text(json.dumps({'objects':[technique, {**technique,'id':'attack-pattern--two','revoked':True}, {'id':'course-of-action--one','type':'course-of-action','description':'Verify authentication controls.'}, {'id':'relationship--one','type':'relationship','relationship_type':'mitigates','source_ref':'course-of-action--one','target_ref':'attack-pattern--one'}]}))
    assert prepare(path, tmp_path/'out') == 1
    record = json.loads((tmp_path/'out/documents.jsonl').read_text())
    assert record['relationships'] == ['relationship--one']
    assert 'Verify authentication controls.' in record['text']
