#!/usr/bin/env python3
"""Show every map label and make the territory sidebar hierarchical."""
import argparse
from pathlib import Path
import re
import shutil
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--root', type=Path, default=Path('.'))
parser.add_argument('--check', action='store_true', help='Validate without writing')
args = parser.parse_args()
p = args.root / 'docs/index.html'
s = p.read_text(encoding='utf-8')
if 'id="panel-up"' in s:
    raise SystemExit('Already applied; no changes made.')

def rep(a, b):
    global s
    if s.count(a) != 1:
        raise SystemExit('Unexpected source; no changes made: ' + a[:100])
    s = s.replace(a, b, 1)

def region(a, b, replacement):
    global s
    start = s.index(a)
    end = s.index(b, start)
    s = s[:start] + replacement + '\n' + s[end:]

rep('.area-label.collision{visibility:hidden}', '')
rep('</style></head>', '''.panel-nav{display:flex;align-items:center;gap:6px;flex-wrap:wrap}.panel-nav button{min-height:36px;padding:6px 9px}.panel-nav button:disabled{opacity:.45}.panel-nav #panel-path{font-size:13px;font-weight:700;overflow-wrap:anywhere;flex:1;min-width:70px}.group-jump{min-height:48px}.group-jump[aria-current=true]{border-color:#155cae}.panel-empty{padding:12px;color:#647988;font-size:13px}
</style></head>''')
rep('<select id="group" aria-label="区域グループ"><option value="">全グループ</option></select>', '')
rep('<div id="summary"></div><div id="list"></div>', '<nav class="panel-nav" aria-label="区域一覧の階層"><button id="panel-root" type="button">全区域</button><button id="panel-up" type="button">‹ 1つ戻る</button><span id="panel-path" aria-live="polite"></span></nav><div id="summary"></div><div id="list"></div>')
rep('重なる区域番号は拡大すると表示されます。', '番号が重なる場合もすべて表示します。選びにくい番号はこの一覧から選べます。')
rep('・区域番号をタップして地点を表示（重なる番号は拡大）', '・区域番号をタップして地点を表示')
rep('placeholder="区域番号で検索" aria-label="区域番号で検索"', 'placeholder="全区域から検索" aria-label="全区域から区域番号で検索"')
region('function layoutLabels(){', '// Group by the actual territory number segments', '''function layoutLabels(){
  if(current!==-1||!map||!map._loaded)return;
  const size=map.getSize();let count=0;
  for(const {marker} of labelItems){
    const el=marker.getElement();if(!el)continue;
    el.classList.remove('collision');el.removeAttribute('aria-hidden');el.tabIndex=0;
    const p=map.latLngToContainerPoint(marker.getLatLng());
    if(p.x>=0&&p.x<=size.x&&p.y>=0&&p.y<=size.y)count++;
  }
  $('count').textContent=`${scopeAreas(groupPath).length}区域 / ${labelItems.length}表示対象 ・ 画面内 ${count}件`;
}''')
region('function renderList(){', 'function closePanel(){', '''// The sidebar follows the map hierarchy and remains open on group navigation.
function panelPath(){return current>=0?areas[current].a.split('-').slice(0,-1):groupPath.slice()}
function panelNavigate(path){
  $('search').value='';showOverview(true,path);$('list').scrollTop=0;
  const first=$('list').querySelector('button');if(first)first.focus();else $('search').focus();
}
function renderList(){
  const q=$('search').value.trim().replace(/[−ーｰ]/g,'-');
  const path=panelPath(), list=$('list');list.replaceChildren();
  $('panel-path').textContent=q?'全区域の検索結果':(['全区域',...path.map((_,i)=>path.slice(0,i+1).join('-'))].join(' › '));
  $('panel-root').disabled=!path.length&&!q;
  $('panel-up').disabled=!path.length&&!q;
  const children=q?areas.filter(d=>d.a.includes(q)).map(d=>({key:d.a,leaf:true,members:[d]})):childGroups(areas,path);
  const total=q?children.length:scopeAreas(path).length;
  $('summary').textContent=q?`${total} / ${areas.length} 区域`:`${children.length} 件 / ${total} 区域`;
  for(const g of children){
    const b=document.createElement('button'),name=document.createElement('span'),info=document.createElement('small');
    if(g.leaf){
      const d=g.members[0],i=areas.indexOf(d);b.className='area-row';b.setAttribute('aria-current',String(i===current));
      name.textContent=d.a;info.textContent=d.p.length+'地点'+(d.p.some(p=>p[3])||d.s||!d.p.length?' ・要確認':'');
      b.onclick=()=>{ $('search').value='';show(i);closePanel() };
    }else{
      b.className='group-jump';name.textContent='グループ '+g.key+' ›';info.textContent=g.members.length+'区域';
      b.onclick=()=>panelNavigate(g.path);
    }
    b.append(name,info);list.append(b);
  }
  if(!children.length){const note=document.createElement('div');note.className='panel-empty';note.textContent='該当する区域がありません。';list.append(note)}
}
function openPanel(){
  $('overlay').hidden=false;$('choose').setAttribute('aria-expanded','true');$('search').value='';renderList();$('list').scrollTop=0;
  const selected=$('list').querySelector('[aria-current=true]');if(selected)selected.scrollIntoView({block:'nearest'});
  $('search').focus();
}''')
rep("$('group').replaceChildren(new Option('全グループ',''));for(const g of new Set(areas.map(d=>d.a.split('-')[0])))$('group').add(new Option(g,g));", '')
rep("$('group').onchange=renderList;", "$('panel-root').onclick=()=>panelNavigate([]);$('panel-up').onclick=()=>{if($('search').value.trim()){ $('search').value='';renderList();$('search').focus();return }panelNavigate(panelPath().slice(0,-1))};")
js = re.search(r'<script>\s*([\s\S]*?)</script>', s)
if not js: raise SystemExit('Inline script missing; no changes made.')
if shutil.which('node'):
    subprocess.run(['node','--check'],input=js.group(1),text=True,check=True)
    print('JavaScript syntax check: passed')
else: print('Node.js not found; syntax check skipped.')
if args.check:
    print('Check passed; no files written.')
else:
    tmp=p.with_suffix('.html.panel.tmp');tmp.write_text(s,encoding='utf-8');tmp.replace(p)
    print('Updated:',p)
