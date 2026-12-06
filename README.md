# 区域地図 v3 — Leaflet + 地理院地図

## 使い方
- 手元確認用 `all-territory-maps.html` はブラウザで直接開く。左上の区域一覧、区域番号検索、グループ絞り込み、前後ボタンで切り替える。
- インターネット接続が必要（Leaflet、背景地図）。地理院淡色地図が既定。右上から標準地図へ切り替え可能。HTTP(S)配信時のみOSMも選択可。
- 青は通常の地点、橙は要確認。日付化・番号欠落は `?`、タップで原表記を確認。同じ番号・異なる座標も残す。座標が不正な行は表示しない。

## GitHub Pages
このプロジェクトの `docs/` だけを GitHub Pages の公開元にする（Settings → Pages → Deploy from a branch → main /docs）。公開ソースには実座標は含まれない。
- 区域カードのリンクは `https://OWNER.github.io/REPO/#v2....`。単独の区域だけを表示する。v1リンクも閲覧可能。
- 全区域切り替えを公開版で使うには、URL末尾なしのページを開き、手元の `catalog.json` をファイル選択する。データはブラウザ内で読み込むだけ。ページを再読み込みした場合は再選択が必要。全区域入りHTMLやcatalog.jsonを公開場所に配置しない。
- リンクやカタログは暗号化されていない。第三者への共有に注意。タイル提供元には表示範囲が伝わる。アクセス認証は実装していない。

## データ生成（Python 3、追加ライブラリ不要）
```bash
python scripts/build_maps.py ./input.zip --output ./private --base-url https://OWNER.github.io/REPO/
```
入力はZIP・CSVフォルダ・単一CSVに対応。元ファイルは変更しない。
出力：`all-territory-maps.html`（手元用）、`catalog.json`（全区域データ）、`map_links.csv`（個別リンク）、`review.csv`（要確認・補正の一覧）、`summary.json`（集計）。すべて非公開で管理する。`--base-url` を省略するとリンク表はフラグメントのみとなる。座標は地図表示用に小数点6桁に丸める。

区域カードへのリンク挿入は未実装・未実施。区域カードのリンク挿入先を確認後に別途行う。
