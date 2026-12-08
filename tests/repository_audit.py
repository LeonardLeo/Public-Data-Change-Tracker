"""Inventory tracked text, validate local README links and guard presentation copy."""
import json
import re
import subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
tracked=subprocess.check_output(['git','ls-files','-z'],cwd=ROOT).decode().split('\0')
scanned=[];matches=[];bad=[];broken=[]
pattern=re.compile(r'world\s*bank|not\s+(?:an?\s+)?(?:official|affiliated|endorsed)|not\s+necessarily|independent research project|source not verified|not official|prototype',re.I)
for name in tracked:
    path=ROOT/name
    if not name or not path.is_file():continue
    if path.suffix.lower() not in ('.md','.html','.py','.yml','.yaml','.txt','.json','.js','.css','.csv') and path.name not in ('LICENSE','.gitignore','.gitattributes'):continue
    if path.stat().st_size>2_000_000:continue
    try:content=path.read_text(encoding='utf-8')
    except UnicodeError:continue
    scanned.append(name)
    for i,line in enumerate(content.splitlines(),1):
        if pattern.search(line):
            matches.append({'path':name,'line':i,'matched_terms':sorted(set(m.group(0) for m in pattern.finditer(line)))})
        if path.suffix in ('.html','.md') and re.search(r'not (?:a world bank service|an official world bank service)|source not verified|synthetic data / not official',line,re.I):
            bad.append({'path':name,'line':i})
readme=(ROOT/'README.md').read_text()
for target in re.findall(r'\]\(([^)]+)\)',readme):
    if '://' in target or target.startswith(('#','mailto:')):continue
    if not (ROOT/target.split('#')[0]).is_file():broken.append(target)
old_images=[name for name in tracked if name.startswith('demo/') and name.endswith(('.png','.jpg','.jpeg','.webp'))]
result={'tracked_text_files_scanned':len(scanned),'files':scanned,'language_matches':matches,
        'disallowed_public_copy':bad,'broken_readme_links':broken,'obsolete_demo_images':old_images}
out=ROOT/'artifacts/repository-audit.json';out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2))
print(json.dumps({k:result[k] for k in ('tracked_text_files_scanned','disallowed_public_copy','broken_readme_links','obsolete_demo_images')}))
assert not bad and not broken and not old_images,result
