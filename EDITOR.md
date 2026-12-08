# 区域地図エディター

閲覧ページとは独立した `docs/editor.html` です。公開後のURL:
https://kazunaritsuboi.github.io/imaizumi-map/editor.html

## 導入

この一式をリポジトリのルートに展開します。既存 `docs/index.html`、`data/`、`scripts/build_maps.py` は変更しません。`.github/workflows/pages.yml` は既存のワークフローに編集データの生成とNodeテストを追加した版です。導入前に `git diff` で確認してください。

```bash
git switch main
git pull --ff-only
git switch -c feature/territory-editor
# ZIPをリポジトリのルートへ展開
node --test tests/editor-core.test.cjs
python3 -m unittest discover -s tests -p 'test_*.py'
python3 scripts/build_editor_data.py data
python3 -m http.server 8000 --bind 127.0.0.1
```

http://localhost:8000/docs/editor.html で操作を確認します。`docs/editor-data.json` は公開時にも自動生成されるため、コミット不要です。

```bash
git add docs/editor.html docs/editor.css docs/editor.js docs/editor-core.js scripts/build_editor_data.py scripts/apply_editor_export.py tests/editor-core.test.cjs tests/test_apply_editor_export.py .github/workflows/pages.yml EDITOR.md
git commit -m "Add static territory map editor"
git push -u origin feature/territory-editor
```

GitHubでPRを作成し、mainへマージすると通常のPagesワークフローが実行されます。

## 日常操作

- 左の区域一覧または全体地図の区域ラベルをクリックします。矩形は編集対象ではありません。
- 「＋ ピン追加」から地図をクリックし、番号を入力します。地図上のピンをドラッグすると座標を移動できます。
- ピンまたは右の地点一覧を選択し、番号・緯度・経度を編集、別区域への移動、削除ができます。座標なし・不正な行も一覧から選択・修正できます。
- 「＋ 区域」で新規区域を作成し、「リネーム」「区域削除」で管理します。最後の区域の削除はできません。
- 元に戻す・やり直す（最大40操作）、ブラウザのローカル一時保存に対応します。元CSVが更新された場合、古い下書きは自動適用しません。必要ならJSONで退避できます（自動マージ・JSON再インポートには未対応）。フォーム入力は「変更を適用」を押すと確定します。
- CSVインポートは同名区域の置き換えを確認してから行います。

## 更新の反映

「CSV・ZIP出力」の変更一覧を確認します。選択区域CSV、変更分ZIP、全区域ZIPを利用できます。ZIPの `changes.json` には追加・更新・削除・リネームと元CSVのSHA-256が含まれます。リネームは旧ファイル削除と新ファイル追加です。出力だけでは公開地図は変更されません。

手作業の場合、`data/` の該当CSVを置き換え、`changes.json` の削除対象を削除してください。全区域ZIPも単純な上書きでは削除を反映できないことに注意してください。

安全な反映補助スクリプト（任意・Git操作はしません）:

```bash
git switch main
git pull --ff-only
python3 scripts/apply_editor_export.py ~/Downloads/territory-changes-YYYY-MM-DD.zip
# dry runで競合がないことを確認
python3 scripts/apply_editor_export.py ~/Downloads/territory-changes-YYYY-MM-DD.zip --apply
git status --short
git diff -- data/
git add -A -- data/
git diff --cached --stat
git commit -m "Update territory CSV data"
git push
```

補助スクリプトは全区域ZIPでも変更対象のみを反映します。元ファイルが編集開始時から変更された場合、追加先がすでに存在する場合などは反映前に拒否します。クリーンな作業ツリーで利用してください。CSVを手作業で直接反映する場合は、この競合チェックは行われません。

## データ保全と制約

- CSV原本は唯一の正本。表示用 `catalog.json` からCSVを復元しません。
- 編集用JSONには公開リポジトリに存在する元CSVの全行が含まれます。BOM、元の精度、改行、不正行、重複を読み込みます。未変更のCSVは元の文字列をそのまま出力し、変更されたCSVは行の値を保持しながら再シリアライズします（引用符や改行の表記が変化する場合があります）。
- 既知の誤座標は編集画面に警告付きで表示し、閲覧ページの除外ルールは変更しません。区域番号のリネームにより既存区域URLは無効になります。既知の誤座標を含む区域のリネームや該当ピンの区域間移動は、誤座標を修正・削除するまで制限します（既存除外ルールは元の区域番号に紐付きます）。
- 公開の静的ページです。認証・GitHubトークン・直接書き込み機能はありません。第三者も自分のブラウザで編集できますが、公開更新はGit権限保有者のみです。
- 地図の表示にはネット接続が必要です。地理院地図を既定にしています。
