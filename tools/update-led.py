"""Rebuild only the LED catalog. Do not silently overwrite an externally newer catalog."""
import base64,csv,hashlib,json,re,struct,time
from pathlib import Path
root=Path(__file__).resolve().parents[1]
folder=root/'Anzeigen/LED_STANDARD'
out=root/'anzeigenkatalog.json'
def digest(obj):return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=True,separators=(',',':')).encode()).hexdigest()
basis=json.loads((folder/'basis.json').read_text(encoding='utf-8'))
stand=json.loads((folder/'stand.json').read_text(encoding='utf-8'))
old=json.loads(out.read_text(encoding='utf-8')) if out.exists() else None
if old is not None and digest(old)!=stand['sha256']:
    raise SystemExit('Der bisherige LED-Katalog weicht vom Bearbeitungsstand ab. Nicht überschrieben.')
entries={}
with (folder/'ziele.csv').open(encoding='utf-8-sig',newline='') as f:
    for row in csv.DictReader(f,delimiter=';'):
        code=row['Zielcode'].strip()
        if not re.fullmatch(r'[0-9]{1,8}',code) or code in entries:raise ValueError('Zielcode: '+code)
        entry=dict(basis['targets'].get(code,{'mode':'orange','bold':False}))
        entry['label']=row['Bezeichnung']
        names=[n.strip() for n in row['Bilder'].split('|') if n.strip()]
        if names:
            entry.pop('text',None);entry['sourceFiles']=names;entry['frames']=[]
            entry['frameDurationMs']=int(row['Dauer_ms'] or 2000)
            for name in names:
                if Path(name).name!=name or not name.lower().endswith('.png'):raise ValueError('PNG-Dateiname')
                data=(folder/'Zielbilder'/name).read_bytes()
                if len(data)<24 or data[:8]!=b'\x89PNG\r\n\x1a\n':raise ValueError('PNG: '+name)
                w,h=struct.unpack('>II',data[16:24])
                if not 1<=w<=128 or h!=32:raise ValueError('PNG-Maße: '+name)
                entry['frames'].append(base64.b64encode(data).decode())
        else:
            entry.pop('frames',None);entry.pop('sourceFiles',None);entry.pop('frameDurationMs',None)
            rows=row['Textzeilen'].split('|')
            if not 1<=len(rows)<=2:raise ValueError('Textzeilen '+code)
            entry['text']=rows
        entries[code]=entry
if '999' not in entries:raise ValueError('Startziel 999 fehlt')
next={**basis,'targets':entries}
if old is not None and {k:v for k,v in next.items() if k not in ('revision','version')}=={k:v for k,v in old.items() if k not in ('revision','version')}:raise SystemExit(0)
next['revision']=max(int(time.time()*1000),int((old or basis)['revision'])+1)
next['version']=str(next['revision'])
tmp=out.with_suffix('.tmp');tmp.write_text(json.dumps(next,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8');tmp.replace(out)
(folder/'stand.json').write_text(json.dumps({'sha256':digest(next),'revision':next['revision']},indent=2)+'\n',encoding='utf-8')
