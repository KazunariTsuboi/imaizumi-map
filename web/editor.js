'use strict';
(() => {
// IMAIZUMI_OVERLAP_V1: use screen-space offsets, never mutate CSV coordinates.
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

const C=EditorCore,$=id=>document.getElementById(id),storageKey='imaizumi-editor-v1';
let source,base=[],files=[],area=null,selected=-1,map,layer,overlapLines,adding=false,undo=[],redo=[],ready=false,overviewView=null;
const current=()=>files.find(f=>f.area===area);
const say=s=>{$('notice').textContent=s;};
const snapshot=()=>C.clone({files,area,selected});
function restore(s){files=s.files;area=s.area;selected=s.selected;adding=false;render();}
function saveDraft(){try{const d=C.diff(base,files);if(d.added.length+d.updated.length+d.deleted.length){localStorage.setItem(storageKey,JSON.stringify({fingerprint:source.fingerprint,state:snapshot()}));$('draftStatus').textContent='ブラウザに一時保存済み';}else{localStorage.removeItem(storageKey);$('draftStatus').textContent=''} }catch(e){$('draftStatus').textContent='一時保存できません。早めにZIP出力してください。';}}
function mutate(fn){const before=snapshot();fn();undo.push(before);if(undo.length>40)undo.shift();redo=[];adding=false;render();saveDraft();}
function setArea(a){if(area===null&&a!==null)overviewView={center:map.getCenter(),zoom:map.getZoom()};area=a;selected=-1;adding=false;render();if(a===null&&overviewView)map.setView(overviewView.center,overviewView.zoom,{animate:false});else fit();}
function issue(f,r){const p=C.point(r);if(!r.some(s=>s.trim()))return '空行';if(!p)return '座標なし・不正';if(source.excluded?.some(x=>x[0]===f.area&&x[1]===C.norm(r[0])&&Math.abs(x[2]-p[0])<0.0000005&&Math.abs(x[3]-p[1])<0.0000005))return '既知の誤座標（閲覧用地図では除外）';if(!/^\d{1,8}(?:-\d{1,8})?[Ff]?$/.test(C.norm(r[0])))return '番号要確認';if(f.rows.some(x=>x!==r&&C.norm(x[0])===C.norm(r[0])&&C.point(x)))return '同番号・重複要確認';return '';}
function visiblePoints(f){return f.rows.map((r,i)=>({r,i,p:C.point(r),warning:issue(f,r)})).filter(x=>x.p);}
function icon(label,classes,style='pin-icon'){const el=document.createElement('span');el.className=classes;el.textContent=label||'?';return L.divIcon({className:style,html:el,iconSize:style==='pin-icon'?[46,34]:[72,25],iconAnchor:style==='pin-icon'?[23,17]:[36,12]});}
function initMap(){map=L.map('map',{minZoom:5,maxZoom:21}).setView([35.45,139.4],13);const attribution='<a href="https://maps.gsi.go.jp/development/ichiran.html">国土地理院</a>';const layers={'地理院地図（淡色）':L.tileLayer('https://cyberjapandata.gsi.go.jp/xyz/pale/{z}/{x}/{y}.png',{maxNativeZoom:18,maxZoom:21,attribution}),'地理院地図（標準）':L.tileLayer('https://cyberjapandata.gsi.go.jp/xyz/std/{z}/{x}/{y}.png',{maxNativeZoom:18,maxZoom:21,attribution}),'OpenStreetMap':L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxNativeZoom:19,maxZoom:21,attribution:'© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'})};layers['地理院地図（淡色）'].addTo(map);L.control.layers(layers).addTo(map);overlapLines=L.layerGroup().addTo(map);layer=L.featureGroup().addTo(map);map.on('zoomend',()=>{if(current())drawMap()});map.on('click',e=>{if(!adding||!current())return;const f=current();const proposed=String(Math.max(0,...f.rows.map(r=>/^\d+$/.test(r[0])?Number(r[0]):0))+1);const label=prompt('新しい地点番号',proposed);if(label===null)return;if(!validateLabel(label,f,-1))return;mutate(()=>{f.rows.push([C.norm(label),coordinate(e.latlng)]);selected=f.rows.length-1;});say('地点を追加しました。');});window.addEventListener('resize',()=>map.invalidateSize());}
const coordinate=p=>`${p.lat.toFixed(8)}, ${p.lng.toFixed(8)}`;
function fit(){const f=current();const bounds=f?L.latLngBounds(visiblePoints(f).map(x=>x.p)):layer.getBounds();if(bounds.isValid())map.fitBounds(bounds,{padding:f?[70,75]:[36,36],maxZoom:f?19:16});}
function drawMap(){layer.clearLayers();overlapLines.clearLayers();const f=current();if(f){const centers=new Set();for(const {r,i,p,warning,shown,shared,displaced} of overlapLayout(map,visiblePoints(f),selected)){if(displaced)overlapLine(overlapLines,p,shown);if(shared&&!centers.has(JSON.stringify(p))){centers.add(JSON.stringify(p));overlapCenter(overlapLines,p)}const draggable=!shared||i===selected;const m=L.marker(shown,{icon:icon(r[0],(warning?'warn ':'')+(i===selected?'selected':'')),title:(r[0]||'番号なし')+(shared&&!draggable?'（クリックして選択）':''),draggable,riseOnHover:true,zIndexOffset:i===selected?1000:0}).addTo(layer);m.on('click',()=>select(i,false));m.on('dragend',e=>{if(!draggable)return;const next=e.target.getLatLng();mutate(()=>{f.rows[i][1]=coordinate(next);selected=i;});say('地点を移動しました。');});}}else{for(const f of files){const pts=visiblePoints(f).filter(x=>!x.warning.startsWith('既知の誤座標'));if(!pts.length)continue;const bounds=L.latLngBounds(pts.map(x=>x.p));L.rectangle(bounds.pad(.09),{interactive:false,color:'#2563a6',weight:1,fillOpacity:.07}).addTo(layer);L.marker(bounds.getCenter(),{icon:icon(f.area,'','area-icon'),title:'区域 '+f.area,riseOnHover:true}).on('click',()=>setArea(f.area)).addTo(layer);}}}
function node(tag,text,cls){const el=document.createElement(tag);el.textContent=text;if(cls)el.className=cls;return el;}
function listAreas(){const search=$('search').value.trim();const d=C.diff(base,files),changed=new Set([...d.added,...d.updated]);const out=$('areaList');out.replaceChildren();for(const f of [...files].sort(C.order)){if(!f.area.includes(search))continue;const b=node('button',f.area,'area'+(f.area===area?' active':'')+(changed.has(f.name)?' changed':''));b.append(node('small',`${visiblePoints(f).length}地点`));b.onclick=()=>setArea(f.area);out.append(b);}}
function select(i,pan){selected=i;render();const p=C.point(current().rows[i]);if(p&&pan)map.panTo(p);}
function renderDetails(){const f=current(),out=$('rows');out.replaceChildren();if(!f){out.append(node('p','区域を選択してください。'));$('pinForm').hidden=true;return;}f.rows.forEach((r,i)=>{const warning=issue(f,r);const b=node('button',`${r[0]||'（番号なし）'}`,'point-row'+(i===selected?' active':'')+(warning?' warn':''));b.append(node('small',warning||'地点 '+(i+1)));b.onclick=()=>select(i,true);out.append(b);});if(!f.rows.length)out.append(node('p','地点がありません。地図上で追加できます。'));const r=f.rows[selected];$('pinForm').hidden=!r;if(!r)return;const p=C.point(r);$('pinLabel').value=r[0]||'';$('lat').value=p?p[0]:'';$('lng').value=p?p[1]:'';$('rowWarning').textContent=[issue(f,r),r.length!==2||!p?'元データ: '+JSON.stringify(r):''].filter(Boolean).join(' / ');const target=$('targetArea');target.replaceChildren();for(const other of [...files].sort(C.order)){if(other!==f){const o=node('option',other.area);o.value=other.area;target.append(o);}}$('moveArea').disabled=!target.options.length;}
function render(){if(!ready)return;const f=current();if(!f){area=null;selected=-1;}else if(!f.rows[selected])selected=-1;const d=C.diff(base,files);const dirty=d.added.length+d.updated.length+d.deleted.length;$('summary').textContent=`${files.length}区域 ｜ 追加 ${d.added.length}・更新 ${d.updated.length}・削除 ${d.deleted.length}（リネーム ${d.renamed.length}）`;for(const id of ['newArea','overview','fit','review','download','import'])$(id).disabled=false;for(const id of ['rename','deleteArea','addPin'])$(id).disabled=!f;$('undo').disabled=!undo.length;$('redo').disabled=!redo.length;$('reset').disabled=!dirty;$('areaTitle').textContent=f?'区域 '+f.area:'全区域地図';window.TerritorySheetLinks?.show(f?.area ?? null);$('areaCount').textContent=f?`${visiblePoints(f).length}地点 / ${f.rows.length}行`:`${files.length}区域`;$('addPin').setAttribute('aria-pressed',String(adding));$('addPin').textContent=adding?'追加モード解除':'＋ ピン追加';$('map').classList.toggle('adding',adding);$('mapHint').textContent=adding?'地図上をクリックして地点を追加してください。':f?'ピンをクリックして選択、ドラッグして移動。同一座標のピンは選択後に元の位置で移動できます。':'区域番号ラベルまたは一覧から選択。';listAreas();drawMap();renderDetails();}
function validateLabel(label,f,ignore){const n=C.norm(label);if(!/^\d{1,8}(?:-\d{1,8})?[Ff]?$/.test(n)){alert('番号は 1、12-2、3F のような形式で入力してください。');return false;}if(f.rows.some((r,i)=>i!==ignore&&C.norm(r[0])===n)&&!confirm('同じ番号が存在します。この番号で続けますか？'))return false;return true;}
function askArea(initial=''){const a=prompt('区域番号（例: 2-1-1）',initial);if(a===null)return null;const n=C.norm(a);if(!C.validArea(n)||files.some(f=>f.area===n&&f.area!==initial)){alert('区域番号が不正、または重複しています。');return null;}return n;}
$('newArea').onclick=()=>{const n=askArea();if(!n)return;mutate(()=>{files.push(C.readFile(n+'.csv','番号,座標\n"番号","位置情報"\n'));area=n;selected=-1;});say('区域を追加しました。地図を移動して地点を追加してください。');};
$('rename').onclick=()=>{const f=current();if(f.rows.some(r=>issue(f,r).startsWith('既知の誤座標'))){alert('リネーム前に、警告付きの既知の誤座標を修正または削除してください。');return;}const n=askArea(f.area);if(!n||n===f.area)return;mutate(()=>{f.area=n;f.name=n+'.csv';area=n;});say('区域をリネームしました。旧CSVの削除が必要です。');};
$('deleteArea').onclick=()=>{const f=current();if(files.length===1){alert('最後の区域は削除できません。');return;}if(!confirm(`区域 ${f.area} と全 ${f.rows.length} 行を削除しますか？`))return;mutate(()=>{files=files.filter(x=>x!==f);area=null;selected=-1;});fit();};
$('addPin').onclick=()=>{adding=!adding;render();};$('overview').onclick=()=>setArea(null);$('fit').onclick=fit;$('search').oninput=listAreas;
$('pinForm').onsubmit=e=>{e.preventDefault();const f=current(),r=f.rows[selected],label=$('pinLabel').value;if(!validateLabel(label,f,selected))return;const candidate=[C.norm(label),`${$('lat').value.trim()}, ${$('lng').value.trim()}`];if(!C.point(candidate)){alert('緯度・経度の形式または範囲が不正です。');return;}if(r.length!==2&&!confirm('不正な列数の行を2列に修正しますか？'))return;mutate(()=>{f.rows[selected]=candidate;});map.panTo(C.point(candidate));say('地点を更新しました。');};
$('deletePin').onclick=()=>{const f=current();if(!confirm(`地点 ${f.rows[selected][0]||'番号なし'} を削除しますか？`))return;mutate(()=>{f.rows.splice(selected,1);selected=-1;});};
$('moveArea').onclick=()=>{const f=current(),target=files.find(x=>x.area===$('targetArea').value);if(!target)return;const r=f.rows[selected];if(issue(f,r).startsWith('既知の誤座標')){alert('区域間移動前に既知の誤座標を修正してください。');return;}if(target.rows.some(x=>C.norm(x[0])===C.norm(r[0]))&&!confirm('移動先に同じ番号があります。移動しますか？'))return;mutate(()=>{target.rows.push(f.rows.splice(selected,1)[0]);area=target.area;selected=target.rows.length-1;});fit();say('別の区域へ地点を移動しました。');};
$('undo').onclick=()=>{if(!undo.length)return;redo.push(snapshot());restore(undo.pop());saveDraft();};$('redo').onclick=()=>{if(!redo.length)return;undo.push(snapshot());restore(redo.pop());saveDraft();};
$('reset').onclick=()=>{if(!confirm('すべての未反映の編集を破棄しますか？'))return;undo=[];redo=[];restore({files:C.clone(base),area:null,selected:-1});saveDraft();fit();say('公開中の元CSVに戻しました。');};
$('import').onchange=async e=>{try{const inputs=Array.from(e.target.files);if(!inputs.length)return;const loaded=[];for(const input of inputs){const csv=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(await input.arrayBuffer());const f=C.readFile(input.name,csv);if(loaded.some(x=>x.area===f.area))throw Error('読み込みファイル内で区域が重複しています');loaded.push(f);}if(!confirm(`${loaded.length}件のCSVを読み込みます。同名区域は置き換えます。`))return;mutate(()=>{for(const f of loaded){const old=files.find(x=>x.area===f.area);if(old){f.origin=old.origin;f.name=old.name;files=files.filter(x=>x!==old);}files.push(f);}area=loaded[0].area;selected=-1;});fit();say('CSVを読み込みました。');}catch(err){alert(err.message);}finally{e.target.value='';}};
function download(name,blob){const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);}
function openDialog(){const d=C.diff(base,files);$('changeText').textContent=[['追加',d.added],['更新',d.updated],['削除（Gitでも削除）',d.deleted],['リネーム',d.renamed.map(x=>x.from+' → '+x.to)]].map(([n,v])=>`${n} ${v.length}件\n${v.join('\n')||'なし'}`).join('\n\n');$('oneCSV').disabled=!current();$('changedZIP').disabled=!(d.added.length+d.updated.length+d.deleted.length);$('changesDialog').showModal();}
$('review').onclick=openDialog;$('download').onclick=openDialog;$('closeDialog').onclick=()=>$('changesDialog').close();$('oneCSV').onclick=()=>{const f=current();if(f)download(f.name,new Blob([C.output(f)],{type:'text/csv;charset=utf-8'}));};
function exportZip(mode){const m=C.manifest(base,files,source,mode),entries=m.selected.map(f=>['data/'+f.name,C.output(f)]);entries.push(['changes.json',JSON.stringify(m.metadata,null,2)+'\n']);download(`territory-${mode}-${new Date().toISOString().slice(0,10)}.zip`,C.zip(entries));say('ZIPを出力しました。Git反映までは公開地図は更新されません。');}
$('changedZIP').onclick=()=>exportZip('changes');$('allZIP').onclick=()=>exportZip('all');
window.addEventListener('beforeunload',e=>{if(!ready)return;const d=C.diff(base,files);if(d.added.length+d.updated.length+d.deleted.length){e.preventDefault();e.returnValue='';}});
(async()=>{try{if(!window.L)throw Error('Leafletを読み込めません。ネット接続を確認してください。');const response=await fetch('./editor-data.json',{cache:'no-store'});if(!response.ok)throw Error('editor-data.json HTTP '+response.status);source=await response.json();if(source.version!==1||!source.files?.length)throw Error('編集用データの形式が不正です');base=source.files.map(f=>C.readFile(f.name,f.csv,f.sha256));if(new Set(base.map(f=>f.area)).size!==base.length)throw Error('区域番号が重複しています');files=C.clone(base);let restored=false;try{const raw=localStorage.getItem(storageKey);if(raw){const d=JSON.parse(raw);if(d.fingerprint===source.fingerprint&&confirm('前回の編集中データを復元しますか？')){files=d.state.files;area=d.state.area;selected=d.state.selected;restored=true;}else if(d.fingerprint!==source.fingerprint){if(confirm('公開元CSVが更新されています。古い下書きをJSONで退避しますか？'))download('old-editor-draft.json',new Blob([raw],{type:'application/json'}));localStorage.setItem(storageKey+'-stale',raw);localStorage.removeItem(storageKey);}else localStorage.removeItem(storageKey);}}catch(e){$('draftStatus').textContent='下書きの復元に失敗しました';}initMap();ready=true;render();fit();if(restored)saveDraft();say(restored?'前回の編集中データを復元しました。':'公開中の元CSVを読み込みました。変更はブラウザ内にのみ保存されます。');}catch(e){say('読み込み失敗: '+e.message+'。ローカルでは python3 scripts/build_site.py を実行し、dist/ をHTTPサーバーで開いてください。');}})();
})();
