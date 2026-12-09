#!/usr/bin/env python3
"""Build territory catalog and per-area links from ZIP or directory. No input mutation."""
import argparse, base64, collections, csv, io, json, math, re, unicodedata, zipfile, zlib
from pathlib import Path
from urllib.parse import urlsplit

# Confirmed erroneous coordinate; match area, label and rounded coordinates.
# A corrected coordinate for the same label remains eligible for display.
EXCLUDED_POINTS = {('8-4-7', '1', 35.431662, 139.384815)}

def norm(s): return unicodedata.normalize('NFKC',s).strip().translate(str.maketrans({'−':'-','–':'-','—':'-','ｰ':'-','ー':'-','‐':'-','‑':'-'}))
def key(s): return tuple(map(int,s.split('-')))
def encode(d): return 'v2.'+base64.urlsafe_b64encode(zlib.compress(json.dumps(d,ensure_ascii=False,separators=(',',':')).encode(),9)).decode().rstrip('=')
def source_files(path):
    if path.is_dir():
        for p in sorted(path.rglob('*.csv')): yield p.name,p.read_bytes()
    elif path.suffix.lower()=='.zip':
        with zipfile.ZipFile(path) as z:
            for f in z.infolist():
                if not f.is_dir() and f.filename.lower().endswith('.csv'): yield Path(f.filename).name,z.read(f)
    else: yield path.name,path.read_bytes()
def build(path):
    areas={}; issues=[]; stats=collections.Counter()
    def issue(a,line,kind,original,note):
        issues.append([a,line,kind,original,note]);stats[kind]+=1
    for name,raw in source_files(path):
        area=norm(Path(name).stem)
        if not re.fullmatch(r'\d+(?:-\d+)+',area) or area in areas: raise ValueError(f'Invalid or duplicate area: {name}')
        if area!=Path(name).stem: issue(area,0,'区域名補正',Path(name).stem,area)
        rows=list(csv.reader(io.StringIO(raw.decode('utf-8-sig'),newline='')))
        if not rows or rows[0]!=['番号','座標']: raise ValueError(f'Unexpected header: {name}')
        start=1
        if len(rows)>1 and len(rows[1])==2 and (rows[1][1].startswith('位置情報') or rows[1][1]=='備考'):
            start=2
            if rows[1]!=['番号','位置情報']: issue(area,2,'ヘッダー差異',str(rows[1]),'ヘッダーとして除外')
        points=[]; seen=set(); numbers=collections.defaultdict(set); skipped=0; duplicate=0
        for line,row in enumerate(rows[start:],start+1):
            if not row or not any(s.strip() for s in row): continue
            stats['入力行']+=1
            original=row[0].strip(); label=norm(original); flag=''; note=''
            try:
                if len(row)!=2: raise ValueError()
                lat,lng=map(float,row[1].split(','))
                if not (math.isfinite(lat) and math.isfinite(lng) and abs(lat)<=85.05112878 and abs(lng)<=180): raise ValueError()
            except (ValueError,TypeError):
                issue(area,line,'座標なし・不正',original,'地図表示不可（原CSV参照）');skipped+=1;continue
            sig=(label,lat,lng)
            if sig in seen: duplicate+=1;stats['重複除去']+=1;continue
            seen.add(sig)
            if (area,label,round(lat,6),round(lng,6)) in EXCLUDED_POINTS:
                issue(area,line,'指定座標除外',original,'誤座標のため地図表示・矩形計算から除外（原CSV保持）')
                continue
            if re.fullmatch(r'\d{1,8}(?:-\d{1,8})?(?:[Ff])?',label):
                if label!=original: issue(area,line,'番号表記補正',original,label)
                numbers[label].add((lat,lng))
            else:
                m=re.fullmatch(r'(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) (\d{2}) \d{4} (\d\d:\d\d:\d\d) GMT.*',label)
                if m:
                    flag='日付化';note=original
                    label='?' # do not silently guess original number
                    issue(area,line,'日付化番号',original,'番号未確定。座標は表示')
                elif not label:
                    flag='番号欠落';note='CSV '+str(line)+'行目';label='?';issue(area,line,'番号欠落',original,'座標は表示')
                else:
                    flag='番号要確認';note=original;label=label[:24] or '?';issue(area,line,'番号要確認',original,'原表記を表示')
            points.append([label,lat,lng,flag,note,line])
        conflicts={n for n,v in numbers.items() if len(v)>1}
        for p in points:
            if p[0] in conflicts and not p[3]:
                p[3]='同番号・異座標';p[4]='同じ番号に複数の座標があります';issue(area,p[5],'同番号・異座標',p[0],'全地点を表示')
        if not points: issue(area,0,'表示地点なし','','座標データなし')
        areas[area]={'a':area,'p':points,'s':skipped,'d':duplicate}
    return dict(sorted(areas.items(),key=lambda kv:key(kv[0]))),issues,stats

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('--output',type=Path,required=True);p.add_argument('--base-url',default='');p.add_argument('--publish-catalog',action='store_true',help='Legacy option: also copy catalog to dist/');a=p.parse_args()
    root=Path(__file__).resolve().parents[1]
    if any(a.output.resolve().is_relative_to(root / name) for name in ('docs','web','dist')): p.error('Review output must not be under docs/, web/ or dist/')
    if a.base_url:
        u=urlsplit(a.base_url)
        if u.scheme not in ('http','https') or not u.netloc or u.query or u.fragment:p.error('Invalid base URL')
    areas,issues,stats=build(a.source);out=a.output;out.mkdir(parents=True,exist_ok=True)
    catalog={'version':2,'areas':list(areas.values())}
    packed=json.dumps(catalog,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    (out/'catalog.json').write_text(packed,encoding='utf-8')
    if a.publish_catalog:
        (root/'dist').mkdir(exist_ok=True)
        (root/'dist/catalog.json').write_text(packed,encoding='utf-8')
    template=(Path(__file__).resolve().parents[1]/'web/index.html').read_text(encoding='utf-8')
    assert 'const EMBEDDED = null;' in template
    (out/'all-territory-maps.html').write_text(template.replace('const EMBEDDED = null;','const EMBEDDED = '+packed+';',1),encoding='utf-8')
    with (out/'review.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['区域','CSV行','種類','元の値','処理']);w.writerows(issues)
    with (out/'map_links.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['区域番号','地点数','要確認ピン','座標なし','重複除去','地図URL（サイトURL未設定の場合はフラグメント）']);w.writerows([d['a'],len(d['p']),sum(bool(x[3]) for x in d['p']),d['s'],d['d'],a.base_url+'#area='+d['a']] for d in areas.values())
    report={'areas':len(areas),'mapped_areas':sum(bool(d['p']) for d in areas.values()),'pins':sum(len(d['p']) for d in areas.values()),'flagged_pins':sum(bool(x[3]) for d in areas.values() for x in d['p']),'stats':dict(stats),'empty_areas':[d['a'] for d in areas.values() if not d['p']]}
    (out/'summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
