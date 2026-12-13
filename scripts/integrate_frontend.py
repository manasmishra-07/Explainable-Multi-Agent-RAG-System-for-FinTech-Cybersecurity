"""One-time migration of existing connected views into the supplied Sentinel design."""
from pathlib import Path
import json

raise SystemExit('Migration already applied. Edit frontend/src/sentinel and WorkspacePages.tsx directly; rerunning would overwrite integration fixes.')

root = Path(__file__).resolve().parents[1]
p = root / 'frontend/src/App.tsx'
s = p.read_text()
start, end = s.index('export default function App()'), s.index('function Heading(')
s = s[:start] + s[end:]
s += '\nexport {OverviewPage,AlertsPage,IncidentsPage,Investigation,Knowledge,Evaluation,SettingsPage,Heading};\n'
(root / 'frontend/src/WorkspacePages.tsx').write_text(s)
p = root / 'frontend/package.json'
d = json.loads(p.read_text())
d['dependencies']['react-router-dom'] = '^7.1.0'
d['devDependencies'].update({'tailwindcss':'^3.4.17','postcss':'^8.4.49','autoprefixer':'^10.4.20'})
p.write_text(json.dumps(d, indent=2))
p = root / 'frontend/src/sentinel/AgentTopologyCanvas.tsx'
s = p.read_text().replace("['DETECT', 'INVESTIGATE', 'RETRIEVE', 'ANALYZE', 'EXPLAIN', 'RESPOND', 'PROTECT']", "['DETECT', 'ENRICH', 'INVESTIGATE', 'ASSESS', 'RESPOND']")
s = s.replace('/ 7', '/ names.length')
p.write_text(s)
