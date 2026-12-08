#!/usr/bin/env python3
"""Apply hierarchical navigation to the imaizumi-map viewer (docs/index.html)."""
import argparse
import pathlib
import re
import subprocess
import shutil
import hashlib

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--root', type=pathlib.Path, default=pathlib.Path('.'))
parser.add_argument('--check', action='store_true', help='Validate without writing')
args = parser.parse_args()
p = args.root / 'docs/index.html'
original = p.read_text(encoding='utf-8')
s = original
if 'function childGroups(data,path)' in s:
    raise SystemExit('Already applied; no changes made.')
def rep(a, b):
    global s
    if s.count(a) != 1:
        raise SystemExit('Unexpected source version; no changes made. Missing or repeated anchor: '+a[:120])
    s = s.replace(a,b,1)
rep('</style></head>', '''#up{white-space:nowrap} .area-label.group-marker span{background:#eaf2fb;border:2px solid #155cae;color:#17496e;border-radius:9px;padding:6px 10px;display:flex;flex-direction:column;align-items:center;gap:2px;font-size:15px}.area-label.group-marker span small{font-size:10px;font-weight:600;line-height:1.1}.area-label.group-marker:hover span,.area-label.group-marker:focus span{background:#155cae;color:white}.group-jump{display:flex;align-items:center;justify-content:space-between;text-align:left;flex-shrink:0;background:#eaf2fb;color:#155cae}.group-jump small{font-weight:500;font-size:11px}@media(max-width:540px){#up{font-size:12px}}
</style></head>''')
rep('<button id="overview" hidden>', '<button id="up" hidden>‹ 1つ戻る</button><button id="overview" hidden>')
rep('全区域地図では拡大すると重なっていた区域番号が表示されます。','全区域地図では大グループから順に選択できます。重なる区域番号は拡大すると表示されます。')
rep('overviewView=null,pointEntries=[]','groupPath=[],groupViews=new Map(),scopeBounds=null,pointEntries=[]')
rep('if(allBounds?.isValid())map.fitBounds(allBounds,{padding:[18,20],maxZoom:17})','if(scopeBounds?.isValid())map.fitBounds(scopeBounds,{padding:[36,38],maxZoom:17})')
rep('if(current!==-1||!map)return;const used=[];','if(current!==-1||!map||!map._loaded)return;const used=[];')
rep("$('count').textContent=`${areas.length}区域 / 地図表示 ${labelItems.length}区域 ・ 番号 ${count}件`;", "$('count').textContent=`${scopeAreas(groupPath).length}区域 / ${labelItems.length}表示対象 ・ 画面内 ${count}件`;")
start=s.find('// Preserve the overview camera independently')
end=s.find('\nfunction show(i,', start)
if start<0 or end<0:
    raise SystemExit('Unexpected overview source; no changes made.')
new_code=r'''// Group by the actual territory number segments (not by geographic proximity).
function prefixMatches(id,path){const parts=id.split('-');return path.every((p,i)=>parts[i]===p)}
function scopeAreas(path){return areas.filter(d=>prefixMatches(d.a,path))}
function childGroups(data,path){
  const groups=new Map();
  for(const d of data){
    if(!prefixMatches(d.a,path))continue;
    const parts=d.a.split('-'), isLeaf=parts.length<=path.length+1;
    const key=isLeaf?d.a:parts.slice(0,path.length+1).join('-');
    if(!groups.has(key))groups.set(key,{key,path:key.split('-'),leaf:isLeaf,members:[]});
    groups.get(key).members.push(d);
  }
  return [...groups.values()];
}
function groupHash(path){return path.length?'#group='+encodeURIComponent(path.join('-')):'#overview'}
function rememberOverview(){if(current===-1&&map&&map._loaded&&scopeBounds?.isValid()){const c=map.getCenter();groupViews.set(groupPath.join('-'),{center:[c.lat,c.lng],zoom:map.getZoom()})}}
function goUp(){if(current>=0)showOverview(true,areas[current].a.split('-').slice(0,-1));else showOverview(true,groupPath.slice(0,-1))}
function showOverview(update=true,path=[]){
  rememberOverview();current=-1;groupPath=path.slice();
  const key=groupPath.join('-'), children=childGroups(areas,groupPath);
  $('title').textContent=key?'区域グループ '+key:'全区域地図';
  document.title=$('title').textContent+' | 区域地図';
  $('warning').textContent=children.some(g=>!g.leaf)?'・グループをタップして次の階層へ':'・区域番号をタップして地点を表示（重なる番号は拡大）';
  $('prev').disabled=true;$('next').disabled=true;$('fit').disabled=false;$('overview').disabled=!key;$('up').hidden=!key;
  message('');tileError=false;if(update)navigateHash(groupHash(groupPath));
  try{
    initMap();clearLayers();allBounds=L.latLngBounds([]);scopeBounds=L.latLngBounds([]);
    for(const d of areas)if(d.p.length)allBounds.extend(boundsFor(d));
    const entries=[];
    for(const g of children){
      const b=L.latLngBounds([]);
      for(const d of g.members)if(d.p.length)b.extend(boundsFor(d));
      if(!b.isValid())continue;
      scopeBounds.extend(b);entries.push({...g,b,span:(b.getNorth()-b.getSouth())*(b.getEast()-b.getWest())});
    }
    entries.sort((a,b)=>a.span-b.span);
    for(const g of entries){
      const el=document.createElement('span');el.textContent=g.key;
      if(!g.leaf){const small=document.createElement('small');small.textContent=g.members.length+'区域';el.append(small)}
      const title=(g.leaf?'区域 ':'区域グループ ')+g.key;
      const marker=L.marker(g.b.getCenter(),{icon:L.divIcon({className:'area-label'+(g.leaf?'':' group-marker'),html:el,iconSize:g.leaf?[72,28]:[100,48],iconAnchor:g.leaf?[36,14]:[50,24]}),title,alt:title,keyboard:true,riseOnHover:true}).addTo(labels);
      marker.on('click',()=>g.leaf?show(areas.indexOf(g.members[0])):showOverview(true,g.path));
      labelItems.push({marker});
    }
    $('fit').disabled=!scopeBounds.isValid();
    const view=groupViews.get(key);
    if(view){map.invalidateSize({pan:false,animate:false});map.setView(view.center,view.zoom,{animate:false})}
    else if(scopeBounds.isValid())fit();
    else{if(allBounds.isValid())map.fitBounds(allBounds,{padding:[20,20]});else map.setView([35.45,139.4],11);message('表示できる座標がありません。区域一覧から選択できます。')}
    layoutLabels();
  }catch(e){message(e.message)}
  renderList();
}'''
s=s[:start]+new_code+s[end:]
rep("$('overview').disabled=false;message('');tileError=false;if(update)navigateHash('#area='", "$('overview').disabled=false;$('up').hidden=d.a.split('-').length<2||$('overview').hidden;message('');tileError=false;if(update)navigateHash('#area='")
rep('overviewView=null;allBounds=null;areas=cat.areas','groupViews.clear();groupPath=[];scopeBounds=null;allBounds=null;current=-1;areas=cat.areas')
rep("$('overview').onclick=()=>showOverview();","$('overview').onclick=()=>showOverview();$('up').onclick=goUp;")
rep("if(hash.startsWith('#area=')){",r"if(hash.startsWith('#group=')){const key=decodeURIComponent(hash.slice(7));const path=key.split('-');if(/^\d+(?:-\d+)*$/.test(key)&&areas.some(d=>prefixMatches(d.a,path)&&d.a.split('-').length>path.length)){showOverview(false,path);return}showOverview(false);message('指定された区域グループが見つかりません。');return}if(hash.startsWith('#area=')){")
rep("$('list').replaceChildren();$('summary').textContent=", "$('list').replaceChildren();if(!q){const path=g?[g]:(current<0?groupPath:[]);const groups=childGroups(areas,path).filter(x=>!x.leaf);for(const group of groups){const button=document.createElement('button');button.className='group-jump';const name=document.createElement('span');name.textContent='グループ '+group.key+' ›';const info=document.createElement('small');info.textContent=group.members.length+'区域';button.append(name,info);button.onclick=()=>{showOverview(true,group.path);closePanel()};$('list').append(button)}}$('summary').textContent=")
# Validate the actual output before writing when Node.js is available.
js=re.search(r'<script>\s*([\s\S]*?)</script>', s)
if not js:
    raise SystemExit('Inline JS not found; no changes made.')
if shutil.which('node'):
    subprocess.run(['node','--check'],input=js.group(1),text=True,check=True)
    print('JavaScript syntax check: passed')
    catalog=args.root/'docs/catalog.json'
    if catalog.is_file():
        helpers=new_code[:new_code.index('function groupHash')]
        test=helpers+r'''
const fs=require('node:fs'), assert=require('node:assert/strict');
const areas=JSON.parse(fs.readFileSync(process.argv[1],'utf8')).areas;
function walk(path){return childGroups(areas,path).flatMap(g=>g.leaf?g.members.map(d=>d.a):walk(g.path))}
const ids=walk([]);assert.deepEqual(ids.sort(),areas.map(d=>d.a).sort());
assert.equal(prefixMatches('11-1-1',['1']),false);
console.log('Hierarchy check:',childGroups(areas,[]).length,'top groups;',ids.length,'territories');
'''
        subprocess.run(['node','-e',test,str(catalog)],check=True)
else:
    print('Node.js not found; syntax check skipped.')
if args.check:
    print('Check passed; no files written.')
else:
    tmp=p.with_suffix('.html.hierarchy.tmp')
    tmp.write_text(s,encoding='utf-8')
    tmp.replace(p)
    print('Updated:',p)
