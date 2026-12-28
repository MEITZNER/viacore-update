"""Build a versioned, atomic BUSE package from the five original HEX files."""
import hashlib,json,time,csv,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
FOLDER=ROOT/'BUSE/450'
def decode(raw):
    data={}; eof=False
    for line in raw.splitlines():
        if not line.startswith(b':') or eof: raise ValueError('HEX record')
        b=bytes.fromhex(line[1:].decode('ascii'))
        if len(b)<5 or len(b)!=b[0]+5 or sum(b)%256: raise ValueError('HEX checksum')
        addr=int.from_bytes(b[1:3],'big')
        if b[3]==0:
            for i,v in enumerate(b[4:-1]):
                if addr+i in data: raise ValueError('overlap')
                data[addr+i]=v
        elif b[3]==1 and b[0]==0 and addr==0: eof=True
        else: raise ValueError('unsupported HEX record')
    if not eof or not data or max(data)>65535: raise ValueError('HEX end')
    d=bytes(data.get(i,255) for i in range(max(data)+1))
    tables=[]
    for off in (23,25):
        pos=int.from_bytes(d[off:off+2],'big'); table={}
        if pos!=0x4f:
            while d[pos]!=255:
                code=d[pos:pos+4].decode('ascii')
                n=int.from_bytes(d[pos+4:pos+6],'little')
                if len(code)!=4 or any(c not in '0123456789X' for c in code) or code in table or n<1 or d[pos+5+n]!=13: raise ValueError('BUSE table')
                table[code]=d[pos+6:pos+6+n];pos+=6+n
        tables.append(table)
    return tables
def main():
    panels={};tables=[]
    for i in range(1,6):
        name=f'PANEL{i}.HEX';raw=(FOLDER/name).read_bytes()
        tables.append(decode(raw))
        panels[name]={'sha256':hashlib.sha256(raw).hexdigest(),'hex':raw.decode('ascii')}
    lines,targets=tables[0]
    if not targets or '0999' not in targets or '0000' not in lines or set('000X 00XX 0XXX XXXX'.split())-set(lines): raise ValueError('incomplete front panel')
    if tables[1][0] or set(tables[1][1])!=set(targets) or any(set(t[0])!=set(lines) or t[1] for t in tables[2:]): raise ValueError('inconsistent five panels')
    mapping={}
    with (FOLDER/'fahrziele.csv').open(encoding='utf-8-sig',newline='') as f:
        for row in csv.DictReader(f,delimiter=';'):
            key=row['Fahrplancode'].strip(); dest=row['BUSE-Zielcode'].strip().zfill(4)
            if not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',key) or key in mapping or dest not in targets: raise ValueError('Fahrziel-Zuordnung: '+key)
            mapping[key]=dest
    def frames(raw):
        result=[]; rows=[]
        for chunk in raw.split(b'\n'):
            rows=[m.group(1).decode('cp437').strip() for m in re.finditer(rb'\x1bx...([^\x00-\x1f]+)',chunk) if m.group(1).strip()]
            if rows: result.append(' / '.join(rows))
        return ' | '.join(result)
    with (FOLDER/'zielliste.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.writer(f,delimiter=';');w.writerow(['Zielcode','Frontanzeige','Seite rechts'])
        for key in sorted(targets):w.writerow([key,frames(targets[key]),frames(tables[1][1][key])])
    out=FOLDER/'paket.json' 
    old=json.loads(out.read_text()) if out.exists() else {}
    if old.get('panels')==panels and old.get('tripTargets')==mapping and old.get('schemaVersion')==1 and old.get('vehicle')=='450':return
    rev=max(int(time.time()*1000),int(old.get('revision',0))+1)
    tmp=out.with_suffix('.tmp')
    tmp.write_text(json.dumps({'schemaVersion':1,'vehicle':'450','revision':rev,'panels':panels,'tripTargets':mapping},ensure_ascii=True,separators=(',',':'))+'\n',encoding='utf-8')
    tmp.replace(out)
    print(f'{len(targets)} Ziele, {len(lines)} Linienregeln, Revision {rev}')
if __name__=='__main__':main()
