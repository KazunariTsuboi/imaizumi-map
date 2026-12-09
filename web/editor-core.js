/* Pure CSV, change tracking and ZIP helpers; also usable in Node tests. */
(function (root) {
  'use strict';
  const norm = s => String(s).normalize('NFKC').trim().replace(/[−–—ｰー‐]/g, '-');
  const validArea = s => /^\d+(?:-\d+)+$/.test(s);
  function parseCSV(text) {
    let s = text.replace(/^\uFEFF/, ''), rows = [], row = [], field = '', quoted = false, closed = false;
    function cell() { row.push(field); field = ''; closed = false; }
    function line() { cell(); rows.push(row); row = []; }
    for (let i = 0; i < s.length; i++) {
      const c = s[i];
      if (quoted) {
        if (c === '"') { if (s[i+1] === '"') { field += '"'; i++; } else { quoted = false; closed = true; } }
        else field += c;
      } else if (c === ',') cell();
      else if (c === '\n' || c === '\r') { if (c === '\r' && s[i+1] === '\n') i++; line(); }
      else if (c === '"' && !field && !closed) quoted = true;
      else { if (closed || c === '"') throw Error('CSVの引用符が不正です'); field += c; }
    }
    if (quoted) throw Error('CSVの引用符が閉じていません');
    if (field || row.length || closed) line();
    return rows;
  }
  function readFile(name, csv, sha256 = null) {
    const area = norm(name.replace(/\.csv$/i, ''));
    if (!validArea(area) || !/\.csv$/i.test(name) || /[\\/]/.test(name)) throw Error('区域番号の形式が不正です: ' + name);
    const rows = parseCSV(csv);
    if (JSON.stringify(rows[0]) !== JSON.stringify(['番号','座標'])) throw Error('CSVヘッダーが不正です: ' + name);
    const second = rows[1]?.length === 2 && (rows[1][1].startsWith('位置情報') || rows[1][1] === '備考');
    return {name, area, origin: sha256 ? name : null, original: csv, originalRows: JSON.stringify(rows), sha256,
      head: rows.slice(0, second ? 2 : 1), rows: rows.slice(second ? 2 : 1), bom: csv.startsWith('\uFEFF'), eol: csv.includes('\r\n') ? '\r\n' : '\n'};
  }
  function output(f) {
    const rows = [...f.head, ...f.rows];
    if (JSON.stringify(rows) === f.originalRows) return f.original;
    const escape = s => '"' + String(s).replace(/"/g, '""') + '"';
    return (f.bom ? '\uFEFF' : '') + rows.map((r,i) => i === 0 ? '番号,座標' : r.map(escape).join(',')).join(f.eol) + f.eol;
  }
  function point(row) {
    if (row.length !== 2) return null;
    const parts = row[1].split(',').map(s=>s.trim());
    if (parts.length !== 2 || parts.some(s=>!s || !/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(s))) return null;
    const [lat,lng] = parts.map(Number);
    return Number.isFinite(lat) && Number.isFinite(lng) && Math.abs(lat)<=85.05112878 && Math.abs(lng)<=180 ? [lat,lng] : null;
  }
  const clone = x => JSON.parse(JSON.stringify(x));
  const order = (a,b) => a.area.localeCompare(b.area, 'ja', {numeric:true});
  function diff(base, files) {
    const old = new Map(base.map(f=>[f.name,f]));
    const now = new Map(files.map(f=>[f.name,f]));
    const added = [], updated = [], deleted = [], renamed = [];
    for (const f of files) {
      if (!old.has(f.name)) added.push(f.name);
      else if (output(f) !== old.get(f.name).original) updated.push(f.name);
      if (f.origin && f.origin !== f.name && old.has(f.origin)) renamed.push({from:f.origin,to:f.name});
    }
    for (const f of base) if (!now.has(f.name)) deleted.push(f.name);
    return {added,updated,deleted,renamed};
  }
  const encoder = new TextEncoder();
  const crcTable = Uint32Array.from({length:256},(_,n)=>{for(let k=0;k<8;k++)n=n&1?0xedb88320^(n>>>1):n>>>1;return n>>>0;});
  function crc32(bytes) {let c=0xffffffff; for(const b of bytes)c=crcTable[(c^b)&255]^(c>>>8);return (c^0xffffffff)>>>0;}
  // Standard ZIP STORE (no dependency, UTF-8 filenames, CRC32).
  function zip(entries) {
    const chunks=[],central=[]; let offset=0,centralSize=0;
    for(const [path,text] of entries){
      const name=encoder.encode(path), data=encoder.encode(text), crc=crc32(data);
      const local=new Uint8Array(30+name.length), l=new DataView(local.buffer);
      l.setUint32(0,0x04034b50,true);l.setUint16(4,20,true);l.setUint16(6,0x800,true);l.setUint16(12,33,true);l.setUint32(14,crc,true);l.setUint32(18,data.length,true);l.setUint32(22,data.length,true);l.setUint16(26,name.length,true);local.set(name,30);
      const cd=new Uint8Array(46+name.length), d=new DataView(cd.buffer);
      d.setUint32(0,0x02014b50,true);d.setUint16(4,20,true);d.setUint16(6,20,true);d.setUint16(8,0x800,true);d.setUint16(14,33,true);d.setUint32(16,crc,true);d.setUint32(20,data.length,true);d.setUint32(24,data.length,true);d.setUint16(28,name.length,true);d.setUint32(42,offset,true);cd.set(name,46);
      chunks.push(local,data);central.push(cd);offset+=local.length+data.length;centralSize+=cd.length;
    }
    const end=new Uint8Array(22), e=new DataView(end.buffer);e.setUint32(0,0x06054b50,true);e.setUint16(8,entries.length,true);e.setUint16(10,entries.length,true);e.setUint32(12,centralSize,true);e.setUint32(16,offset,true);
    return new Blob([...chunks,...central,end],{type:'application/zip'});
  }
  function manifest(base, files, source, mode) {
    const changes=diff(base,files), selected=mode==='all'?files:files.filter(f=>[...changes.added,...changes.updated].includes(f.name));
    return {changes, selected, metadata:{version:1,mode,source_fingerprint:source.fingerprint,source_revision:source.revision||'',...changes,
      before:Object.fromEntries(base.filter(f=>[...changes.updated,...changes.deleted].includes(f.name)).map(f=>[f.name,f.sha256]))}};
  }
  const api={norm,validArea,parseCSV,readFile,output,point,clone,order,diff,zip,manifest};
  if(typeof module==='object'&&module.exports) module.exports=api; else root.EditorCore=api;
})(typeof globalThis==='object'?globalThis:this);
