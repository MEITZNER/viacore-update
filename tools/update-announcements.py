"""Build the public download index from the centrally maintained files."""
import csv,hashlib,json,math,os
from pathlib import Path
from urllib.parse import quote

def update(root,repository='MEITZNER/viacore-update'):
    root=Path(root);index=root/'ansagen.json';data=json.loads(index.read_text(encoding='utf-8-sig'))
    rules=root/'Ansagen.csv'
    with rules.open(encoding='utf-8-sig',newline='') as f:
        rows=list(csv.reader(f,delimiter=';'))
    if not rows or rows[0]!=['Mandant','Linie','Haltestellen-ID','Haltestelle','Ansage','Gong','Gongdatei','Pause_s','Nach_Abfahrt_m']:
        raise ValueError('Ansagen.csv: Kopfzeile ungueltig')
    for number,row in enumerate(rows[1:],2):
        if len(row)!=9 or not row[0] or not row[2]:raise ValueError(f'Zeile {number}: Spalten/Zuordnung pruefen')
        if row[5].lower() not in ('ja','nein','1','0',''):raise ValueError(f'Zeile {number}: Gong ja/nein')
        if row[4] and row[5].lower() in ('ja','1') and not row[6]:raise ValueError(f'Zeile {number}: Gongdatei fehlt')
        for value,maximum in ((row[7],10),(row[8],100000)):
            if value:
                n=float(value.replace(',','.'))
                if not math.isfinite(n) or not 0<=n<=maximum:raise ValueError(f'Zeile {number}: Zeit/Entfernung ungueltig')
    def meta(path,url):
        b=path.read_bytes();return {'url':url,'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)}
    base=f'https://raw.githubusercontent.com/{repository}/main/'
    data['schemaVersion']=1;data['rules']=meta(rules,base+'Ansagen.csv');data['files']=[];seen=set()
    for path in sorted((root/'Ansagen_Audio').glob('*')):
        if not path.is_file() or path.suffix.lower() not in ('.wav','.mp3','.m4a','.aac','.ogg'):continue
        if path.stat().st_size>16000000:raise ValueError('Aufnahme zu gross: '+path.name)
        if path.name.lower() in seen:raise ValueError('Dateiname doppelt: '+path.name)
        seen.add(path.name.lower());item=meta(path,base+'Ansagen_Audio/'+quote(path.name,safe=''));item['name']=path.name;data['files'].append(item)
    text=json.dumps(data,ensure_ascii=False,indent=2)+'\n';index.write_text(text,encoding='utf-8')
    print(f'{len(rows)-1} Zuordnungszeilen, {len(data["files"])} Zusatzaufnahmen; Downloadliste vorbereitet.')
    return data

if __name__=='__main__':update(Path.cwd(),os.environ.get('GITHUB_REPOSITORY','MEITZNER/viacore-update'))
