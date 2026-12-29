"""Prepare local Tử Vi project profiles. No network calls or shell execution."""
import argparse,json,shlex
from pathlib import Path
from collections import defaultdict
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('client',choices=['codex','claude'])
p.add_argument('project',type=Path,help='An existing project directory')
p.add_argument('--apply',action='store_true',help='Copy local agent profiles and FR matrix, never replace a file')
p.add_argument('--skills',choices=['start','later','all'],default='start',help='Only print the corresponding commands')
a=p.parse_args()
root=Path(__file__).resolve().parent
project=a.project.resolve(strict=True)
if not project.is_dir():p.error('Project path must be a directory')
specs=list((root/a.client/('.'+a.client)/'agents').glob('tuvi-*'))
if len(specs)!=8:p.error('Expected eight agents. Extract all hidden folders first.')
files=[(f,f.relative_to(root/a.client)) for f in specs]
files.append((root/'docs/tuvi/requirements.md',Path('docs/tuvi/requirements.md')))
todo=[]
for src,rel in files:
 dst=project/rel
 if src.is_symlink() or not src.is_file():p.error('Invalid input '+str(src))
 if any((project/q).is_symlink() for q in [rel,*rel.parents]):p.error('Refusing symlink '+str(rel))
 if not dst.resolve().is_relative_to(project):p.error('Invalid target')
 if dst.exists():
  if dst.is_file() and src.read_bytes()==dst.read_bytes():print('Same',rel);continue
  p.error('Conflict, nothing copied. Compare manually: '+str(dst))
 todo.append((src,dst))
for src,dst in todo:
 print('Copy' if a.apply else 'Preview',dst)
 if a.apply:
  dst.parent.mkdir(parents=True,exist_ok=True)
  with dst.open('xb') as out:out.write(src.read_bytes())
print('Skill commands only. Review before running from project root.')
groups=defaultdict(list)
for s in json.loads((root/'catalog.json').read_text(encoding='utf-8'))['info']:
 if a.skills in ['all',s['group']]:groups[s['src']].append(s['name'])
for repo,names in groups.items():
 cmd=['npx','skills','add',repo,'-a',('codex' if a.client=='codex' else 'claude-code')]
 for name in names:cmd+=['--skill',name]
 print(shlex.join(cmd))
