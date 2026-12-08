#!/usr/bin/env python3
"""Normalize the imaizumi-map CSV files and optionally patch both Leaflet pages.
Run from the repository root. Dry run unless --apply. Standard library only.
"""
import argparse
import collections
import csv
import datetime as dt
import decimal
import io
import json
import re
import sys
import unicodedata
import zipfile
from pathlib import Path

MONTHS = {m: i for i, m in enumerate('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(), 1)}
JS_DATE = re.compile(r'(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) (\d{1,2}) (\d{4}) (\d{2}:\d{2}:\d{2}) GMT[+-]\d{4}(?: \(.*\))?')
LABEL = re.compile(r'\d{1,8}(?:-\d{1,8})?[Ff]?')
SLASH_DATE = re.compile(r'(?:(\d{4})/)?(\d{1,2})/(\d{1,2})(?: 00:00(?::00)?)?')
ISO_DATE = re.compile(r'(\d{4})-(\d{2})-(\d{2})(?:[ T]00:00(?::00)?)?')


def norm(s):
    return unicodedata.normalize('NFKC', s).strip().translate(str.maketrans({'−':'-','–':'-','—':'-','ｰ':'-','ー':'-','‐':'-','‑':'-'}))


def parse_date(s):
    """Return (month/day candidate, timestamp kind) for known spreadsheet conversions."""
    m = JS_DATE.fullmatch(s)
    if m:
        month, day, year, time = MONTHS[m[1]], int(m[2]), int(m[3]), m[4]
        if time != '00:00:00':
            return None, 'nonmidnight'
    else:
        m = SLASH_DATE.fullmatch(s) or ISO_DATE.fullmatch(s)
        if not m:
            return None, None
        year, month, day = int(m[1] or 2000), int(m[2]), int(m[3])
    try:
        dt.date(year, month, day)
    except ValueError:
        return None, 'invalid_date'
    return f'{month}-{day}', 'date'


def base_number(s):
    return int(re.match(r'\d+', s)[0]) if LABEL.fullmatch(s) else None


def coord_key(row):
    if len(row) != 2:
        return None
    try:
        parts = row[1].split(',')
        if len(parts) != 2:
            return None
        a, b = (decimal.Decimal(s.strip()) for s in parts)
        if not (a.is_finite() and b.is_finite() and abs(a) <= decimal.Decimal('85.05112878') and abs(b) <= 180):
            return None
        return a, b
    except (decimal.InvalidOperation, ValueError):
        return None


def normalize(raw, area):
    text = raw.decode('utf-8-sig')
    rows = list(csv.reader(io.StringIO(text, newline=''), strict=True))
    if not rows or rows[0] != ['番号','座標']:
        raise ValueError(f'{area}: unexpected header')
    start = 2 if len(rows)>1 and len(rows[1])==2 and (rows[1][1].startswith('位置情報') or rows[1][1]=='備考') else 1
    header, data = rows[:start], rows[start:]
    events = []
    def log(i, action, old, new='', reason=''):
        events.append([area, i+start+1, action, old, new, reason])
    labels = [norm(r[0]) if r else '' for r in data]
    dates = [parse_date(s) if not LABEL.fullmatch(s) else (None, None) for s in labels]
    bases = [base_number(s) for s in labels]
    inferred = {}
    for i, (_,kind) in enumerate(dates):
        if kind != 'nonmidnight': continue
        left_label = labels[i-1] if i>0 else ''
        right_label = labels[i+1] if i+1<len(labels) else ''
        if left_label.isdecimal() and right_label.isdecimal() and int(right_label)-int(left_label)==2 and str(int(left_label)+1) not in labels and coord_key(data[i]) is not None:
            candidate = str(int(left_label)+1)
            inferred[i] = candidate
            bases[i] = int(candidate)
    def neighbors():
        before, after = [], [None]*len(data)
        prev = None
        for b in bases:
            before.append(prev)
            if b is not None: prev = b
        nxt = None
        for i in range(len(data)-1, -1, -1):
            after[i] = nxt
            if bases[i] is not None: nxt = bases[i]
        return before,after
    # Resolve adjacent date groups to a fixed point, using the original row indices.
    confirmed = {}
    while True:
        before,after = neighbors()
        newly = {}
        for i,(candidate,kind) in enumerate(dates):
            if kind != 'date' or i in confirmed: continue
            b = base_number(candidate)
            left,right = before[i],after[i]
            compatible = (left is None or left <= b) and (right is None or b <= right)
            supported = (left is not None and right is not None) or any(x is not None and abs(x-b)<=1 for x in (left,right))
            if compatible and supported: newly[i] = (left,right,b)
        if not newly: break
        for i,(left,right,b) in newly.items():
            confirmed[i] = (left,right)
            bases[i] = b
    before,after = neighbors()
    restored = []
    for i, row in enumerate(data):
        r = row.copy()
        if not r or not any(x.strip() for x in r):
            restored.append(r); continue
        old, s = r[0], labels[i]
        candidate, kind = dates[i]
        left, right = before[i], after[i]
        if kind == 'date':
            b = base_number(candidate)
            if i in confirmed:
                left,right = confirmed[i]
                r[0] = candidate
                log(i,'date_restored',old,candidate,f'日付の月-日、前後の番号 {left}/{right} と整合')
            else:
                log(i,'review_date',old,candidate,f'前後の番号 {left}/{right} から確定不可、原値保持')
        elif kind == 'nonmidnight':
            # A timestamp is not necessarily a converted branch number.
            if i in inferred:
                candidate = inferred[i]
                r[0] = candidate
                log(i,'sequence_inferred',old,candidate,'直前・直後の整数に挟まれた唯一の欠番。推定につき要確認')
            else:
                log(i,'review_timestamp',old,'','時刻付き日時のため原番号を確定できない。原値保持')
        elif kind == 'invalid_date':
            log(i,'review_date',old,'','不正な日付、原値保持')
        elif LABEL.fullmatch(s):
            if s != old:
                r[0] = s
                log(i,'label_normalized',old,s,'全角・空白・ハイフンの表記補正')
        else:
            log(i,'review_label',old,'','番号の形式が不明、原値保持')
        if coord_key(r) is None:
            log(i,'review_coordinate',r[0],'','座標なし・不正、原行保持')
        restored.append(r)
    seen = {}
    kept = []
    by_label = collections.defaultdict(list)
    by_coord = collections.defaultdict(list)
    for i,r in enumerate(restored):
        p = coord_key(r)
        # Same valid label + exact numeric coordinate = same logical pin.
        # For malformed labels or coordinates, only identical full rows are deduped.
        sig = ('pin',r[0],p) if p is not None and LABEL.fullmatch(r[0]) else ('row',tuple(r))
        if sig in seen:
            log(i,'duplicate_removed',r[0] if r else '',r[0] if r else '',f'同じ番号・座標または完全同一行。元CSV {seen[sig]+start+1} 行目を保持')
            continue
        seen[sig] = i
        kept.append(r)
        if p is not None:
            by_label[r[0]].append((i,p));by_coord[p].append((i,r[0]))
    for label,items in by_label.items():
        if LABEL.fullmatch(label) and len({p for _,p in items})>1:
            for i,_ in items:
                log(i,'review_same_label',label,'','同番号・異座標。根拠なく改番・削除しない')
    shared_groups = 0
    for items in by_coord.values():
        if len(items)>1:
            shared_groups += 1
            for i,label in items:
                log(i,'shared_coordinate_kept',label,label,'同一座標の別番号・行を保持')
    if kept == data:
        return raw,events,len(data),len(kept),shared_groups
    eol = '\r\n' if '\r\n' in text else '\n'
    out=io.StringIO(newline='')
    out.write('番号,座標'+eol)
    writer=csv.writer(out, quoting=csv.QUOTE_ALL, lineterminator=eol)
    writer.writerows(header[1:]+kept)
    result=out.getvalue()
    if not text.endswith(('\n','\r')): result=result.removesuffix(eol)
    result=result.encode('utf-8')
    if raw.startswith(b'\xef\xbb\xbf'): result=b'\xef\xbb\xbf'+result
    return result,events,len(data),len(kept),shared_groups


# Inlined into both pages to preserve the viewer's standalone HTML export.
LAYOUT_JS = r'''// IMAIZUMI_OVERLAP_V1: use screen-space offsets, never mutate CSV coordinates.
function overlapLayout(map, entries, selectedIndex = null) {
  const groups = new Map();
  for (const entry of entries) {
    const key = JSON.stringify(entry.p.map(Number));
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(entry);
  }
  const result = [];
  for (const group of groups.values()) {
    const original = group[0].p;
    if (group.length === 1) {
      result.push({...group[0], shown: original, shared:false, displaced:false});
      continue;
    }
    const center = map.latLngToLayerPoint(original);
    const selected = selectedIndex === null ? null : group.find(e => e.i === selectedIndex);
    if (selected) result.push({...selected, shown:original, shared:true, displaced:false});
    const others = group.filter(e => e !== selected);
    const count = others.length;
    // Multiple rings prevent giant radii for apartment/building groups.
    let at = 0, ring = 0;
    while (at < count) {
      const radius = 54 + ring * 58;
      const capacity = Math.max(2, Math.floor(2 * Math.PI * radius / 57));
      const size = Math.min(capacity, count - at);
      for (let k=0; k<size; k++) {
        const angle = -Math.PI/2 + 2*Math.PI*k/size + ring*.35;
        const shown = map.layerPointToLatLng([center.x + radius*Math.cos(angle), center.y + radius*Math.sin(angle)]);
        result.push({...others[at+k], shown, shared:true, displaced:true});
      }
      at += size; ring++;
    }
  }
  return result;
}
function overlapLine(layer, original, shown) {
  L.polyline([original,shown],{color:'#64748b',weight:1.6,opacity:.8,dashArray:'3 3',interactive:false}).addTo(layer);
}
function overlapCenter(layer, original) {
  L.circleMarker(original,{radius:4,color:'#334155',weight:2,fillColor:'#fff',fillOpacity:1,interactive:false}).addTo(layer);
}
'''


def replace_once(text, old, new, file):
    if text.count(old)!=1:
        raise ValueError(f'{file}: expected exactly one patch anchor: {old[:100]}')
    return text.replace(old,new,1)


def patch_viewer(text):
    file='docs/index.html'
    if 'IMAIZUMI_OVERLAP_V1' in text: return text
    def sub(a,b):
        nonlocal text
        text=replace_once(text,a,b,file)
    sub('const EMBEDDED = null;', 'const EMBEDDED = null;\n'+LAYOUT_JS)
    sub('allBounds,tileError=false,overviewView=null;', 'allBounds,tileError=false,overviewView=null,pointEntries=[],overlapLines;')
    sub('markers=L.featureGroup().addTo(map);labels=L.layerGroup().addTo(map);', 'overlapLines=L.layerGroup().addTo(map);markers=L.featureGroup().addTo(map);labels=L.layerGroup().addTo(map);map.on(\'zoomend\',layoutPointPins);')
    sub('else if(markers.getLayers().length)map.fitBounds(markers.getBounds(),{padding:[35,40],maxZoom:19})', 'else if(areas[current]?.p.length)map.fitBounds(L.latLngBounds(areas[current].p.map(p=>[p[1],p[2]])),{padding:[70,75],maxZoom:19})')
    sub('function clearLayers(){markers.clearLayers();labels.clearLayers();labelItems=[];map.closePopup()}', '''function clearLayers(){markers.clearLayers();labels.clearLayers();overlapLines.clearLayers();pointEntries=[];labelItems=[];map.closePopup()}
function layoutPointPins(){if(current<0||!map||!map._loaded)return;overlapLines.clearLayers();const centers=new Set();for(const e of overlapLayout(map,pointEntries)){e.m.setLatLng(e.shown);if(e.displaced)overlapLine(overlapLines,e.p,e.shown);if(e.shared&&!centers.has(JSON.stringify(e.p))){centers.add(JSON.stringify(e.p));overlapCenter(overlapLines,e.p)}}}''')
    sub("L.marker([lat,lng],{icon,title:'番号 '+n,alt:'番号 '+n,keyboard:true}).bindPopup(popup).addTo(markers)}fit()", "const m=L.marker([lat,lng],{icon,title:'番号 '+n,alt:'番号 '+n,keyboard:true,riseOnHover:true}).bindPopup(popup).addTo(markers);pointEntries.push({p:[lat,lng],m});}fit();layoutPointPins()")
    sub("d.s?`・座標なし ${d.s}行`:''].join('')", "d.s?`・座標なし ${d.s}行`:'',new Set(d.p.map(p=>JSON.stringify([p[1],p[2]]))).size<d.p.length?'・同一地点の番号を点線で展開':''].join('')")
    return text


def patch_editor(text):
    file='docs/editor.js'
    if 'IMAIZUMI_OVERLAP_V1' in text: return text
    def sub(a,b):
        nonlocal text
        text=replace_once(text,a,b,file)
    sub('(() => {\nconst C=', '(() => {\n'+LAYOUT_JS+'\nconst C=')
    sub('selected=-1,map,layer,adding=false', 'selected=-1,map,layer,overlapLines,adding=false')
    sub('layer=L.featureGroup().addTo(map);map.on(\'click\'', "overlapLines=L.layerGroup().addTo(map);layer=L.featureGroup().addTo(map);map.on('zoomend',()=>{if(current())drawMap()});map.on('click'")
    sub('function fit(){if(layer.getLayers().length&&layer.getBounds().isValid())map.fitBounds(layer.getBounds(),{padding:[36,36],maxZoom:area===null?16:19});}', 'function fit(){const f=current();const bounds=f?L.latLngBounds(visiblePoints(f).map(x=>x.p)):layer.getBounds();if(bounds.isValid())map.fitBounds(bounds,{padding:f?[70,75]:[36,36],maxZoom:f?19:16});}')
    old="function drawMap(){layer.clearLayers();const f=current();if(f){for(const {r,i,p,warning} of visiblePoints(f)){const m=L.marker(p,{icon:icon(r[0],(warning?'warn ':'')+(i===selected?'selected':'')),title:r[0]||'番号なし',draggable:true,riseOnHover:true}).addTo(layer);m.on('click',()=>select(i,false));m.on('dragend',e=>{const next=e.target.getLatLng();mutate(()=>{f.rows[i][1]=coordinate(next);selected=i;});say('地点を移動しました。');});}}else{"
    new="""function drawMap(){layer.clearLayers();overlapLines.clearLayers();const f=current();if(f){const centers=new Set();for(const {r,i,p,warning,shown,shared,displaced} of overlapLayout(map,visiblePoints(f),selected)){if(displaced)overlapLine(overlapLines,p,shown);if(shared&&!centers.has(JSON.stringify(p))){centers.add(JSON.stringify(p));overlapCenter(overlapLines,p)}const draggable=!shared||i===selected;const m=L.marker(shown,{icon:icon(r[0],(warning?'warn ':'')+(i===selected?'selected':'')),title:(r[0]||'番号なし')+(shared&&!draggable?'（クリックして選択）':''),draggable,riseOnHover:true,zIndexOffset:i===selected?1000:0}).addTo(layer);m.on('click',()=>select(i,false));m.on('dragend',e=>{if(!draggable)return;const next=e.target.getLatLng();mutate(()=>{f.rows[i][1]=coordinate(next);selected=i;});say('地点を移動しました。');});}}else{"""
    sub(old,new)
    sub('ピンをドラッグして移動、クリックして番号変更・削除。','ピンをクリックして選択、ドラッグして移動。同一座標のピンは選択後に元の位置で移動できます。')
    return text


def patch_builder(text):
    old='points.append([label,round(lat,6),round(lng,6),flag,note,line])'
    new='points.append([label,lat,lng,flag,note,line])'
    if new in text: return text
    return replace_once(text,old,new,'scripts/build_maps.py')


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo',type=Path,default=Path('.'))
    ap.add_argument('--apply',action='store_true',help='write normalized CSV and optionally map changes to the repository')
    ap.add_argument('--csv-only',action='store_true',help='do not patch map pages')
    ap.add_argument('--output',type=Path,default=Path('normalization-output'),help='report and CSV zip destination')
    args=ap.parse_args(); root=args.repo.resolve(); out=args.output.resolve()
    paths=sorted((root/'data').glob('*.csv'))
    if not paths: ap.error('data/*.csv not found; run at the repository root or use --repo')
    changes={}; events=[]; totals=collections.Counter(); files={}
    for p in paths:
        old=p.read_bytes(); new,ev,n0,n1,groups=normalize(old,p.stem)
        files[p.name]=new;events.extend(ev);totals.update(files=1,rows_before=n0,rows_after=n1,shared_coordinate_groups=groups)
        if old!=new: changes[p]=new;totals['changed_csv']+=1
    csv_changed=totals['changed_csv']; patches=[]
    if not args.csv_only:
        for rel,fn in [('docs/index.html',patch_viewer),('docs/editor.js',patch_editor),('scripts/build_maps.py',patch_builder)]:
            p=root/rel;old=p.read_bytes();new=fn(old.decode('utf-8')).encode('utf-8')
            if old!=new: changes[p]=new;patches.append(rel)
    # Detect rows whose interpretation would change after removing duplicate rows.
    for name,raw in files.items():
        again,*_=normalize(raw,Path(name).stem)
        if again!=raw:
            events.append([Path(name).stem,0,'review_second_pass','','','重複除去後の並びで追加補正候補あり。自動再処理せず確認'])
    totals.update(collections.Counter(e[2] for e in events))
    out.mkdir(parents=True,exist_ok=True)
    with (out/'review.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['区域','元CSV行','処理','元番号','新番号・候補','理由']);w.writerows(events)
    with zipfile.ZipFile(out/'normalized-csv.zip','w',zipfile.ZIP_DEFLATED) as z:
        for name,raw in files.items():z.writestr('data/'+name,raw)
    summary={'applied':args.apply,'counts':dict(totals),'changed_csv':csv_changed,'map_patches':patches,'review_required':sum(v for k,v in totals.items() if k.startswith('review_'))+totals['sequence_inferred']}
    (out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    if args.apply:
        for path,data in changes.items():path.write_bytes(data)
    print(json.dumps(summary,ensure_ascii=False,indent=2));print('Report and ZIP:',out)
    if not args.apply: print('Dry run: repository files not modified. Add --apply to write changes.')

if __name__=='__main__':main()
