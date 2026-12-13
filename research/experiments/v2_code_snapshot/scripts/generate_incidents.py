from backend.app.config.settings import ROOT
from scripts.generate_playbooks import PLAYBOOKS


def generate(root=ROOT / 'data'):
    folder = root / 'incidents'
    folder.mkdir(parents=True, exist_ok=True)
    variants = [
        ('overnight review', 'The on-call analyst compared activity with the prior business week.', 'The affected owner confirmed unauthorized activity through a verified channel.'),
        ('shared infrastructure', 'Network evidence initially suggested a cluster; analysts checked independent device indicators.', 'The case remained inconclusive pending device telemetry.'),
        ('service migration', 'The service owner supplied a signed change record and matching maintenance window.', 'The unusual activity was authorized; the alert was closed as a false positive.'),
        ('delayed reporting', 'An audit ingestion delay changed the apparent event order; original timestamps were recovered.', 'Only the corroborated observations were retained in the incident conclusion.'),
        ('customer support referral', 'A support referral supplied independent context without exposing customer secrets.', 'Manual verification and monitoring resolved the investigation.'),
    ]
    index = 0
    for key, (title, triggers, actions) in PLAYBOOKS.items():
        for variant, investigation, resolution in variants:
            index += 1
            iid = f'HIST-{index:03d}'
            content = f'''# {iid}: {title} - {variant}

Synthetic historical training reference. Fictional FinPay. Version 1.0.
Date: 2024-{(index % 12) + 1:02d}-{(index % 27) + 1:02d}
Threat Type: {title}
Severity: {'LOW' if variant == 'service migration' else 'HIGH'} (historical analyst judgment)

## Initial Alert
An earlier platform control reported {triggers}.

## Timeline
08:10 UTC: telemetry entered the review queue.
08:25 UTC: the analyst preserved audit identifiers and contacted the service owner.
09:40 UTC: the team recorded its provisional assessment and next review step.

## Observed Indicators
{triggers}. This reference is not evidence that the same cause explains a new case.

## Affected Assets
Fictional historical tenant H-{index:03d}; authentication and audit services.
No identities, event IDs or descriptions are copied from evaluation injections.

## Root Cause
{'An approved operational change produced unusual telemetry.' if variant == 'service migration' else 'The historical record did not establish a single verified technical root cause.'}

## MITRE ATT&CK Mapping
{'T1110 was considered for repeated authentication failures; mapping remained provisional.' if key in ('brute_force', 'credential_stuffing', 'account_takeover') else 'No technique was assigned without sufficient behavioral evidence.'}

## Investigation
{investigation} The analyst checked contradictions and recorded missing telemetry.

## Response
The team used the {title.lower()} playbook to {actions}.
Consequential actions required explicit analyst authorization.

## Resolution
{resolution}

## Lessons Learned
Keep source timestamps, document exceptions and distinguish hypotheses from facts.
Reassess risk as corroborating or contradictory observations arrive.
'''
            (folder / f'{iid}.md').write_text(content, encoding='utf-8')
    return index


if __name__ == '__main__':
    print(f'Created {generate()} synthetic historical references')
