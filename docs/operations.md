# 運用管理マニュアル

## 1. データと公開の仕組み

```text
data/*.csv ────────────┐
config/sheet-links.json ├─ scripts/build_site.py ─ dist/ ─ GitHub Pages
web/ ──────────────────┘                  └─ output/（確認用）
```

CSVが座標の正本です。Web画面の編集だけでは公開されません。公開物と検証用の生成物はGitに追加しません。docs/ は説明書専用です（ただしリポジトリ自体は公開）。

## 2. 区域を更新する

[編集用地図](https://kazunaritsuboi.github.io/imaizumi-map/editor.html) で地点・区域を編集し、「変更一覧」を確認して「CSV・ZIP出力」→「変更分ZIP」を保存します。最新mainを取得し、まず `apply_editor_export.py` を --apply なしで実行します。競合がなければ --apply で書き込み、Git diffを確認してください。リネーム・削除は旧CSVの削除が必要です。詳細は [編集手順](editor.md) を参照してください。

## 3. 区域カードとの相互リンク

各カードのC1に地図URL（例: `https://kazunaritsuboi.github.io/imaizumi-map/#area=2-1-1`）を設定します。

逆リンクは GAS 等で作成した `config/sheet-links.json` をGitに反映します。旧 `docs/sheet-links.json` ではありません。

```json
{"version":1,"links":{"2-1-1":"https://docs.google.com/spreadsheets/d/EXAMPLE_ID/edit#gid=123"}}
```

例のIDは仮値です。ファイル・該当区域のリンクがない場合はリンクを表示しません。区域の削除・改名時にはC1とJSONも確認します。

## 4. 公開と確認

main の data/、web/、config/、scripts/、tests/ またはワークフロー変更で Actions が実行されます。PRではテストとビルドのみ行い、公開しません。Actionsの成功を確認してから閲覧・編集ページを再読み込みし、対象区域を点検します。失敗時はログを確認し修正、誤更新時は対象コミットをrevertして再公開します。確認用レポートはローカルの output/ にあります。

## 5. 注意事項

- CSVのヘッダーは「番号,座標」、ファイル名は区域番号.csv、UTF-8。番号は文字列として保持します。
- CSVの原本と生成JSONを混同しないでください。
- 公開リポジトリ・公開サイトに個人名、訪問記録、連絡先、非公開情報を登録しないでください。
- 編集ページは認証付き管理画面ではありません。公開更新にはGit権限が必要です。Google Sheetsは共有権限で制御します。
- docs/ も公開リポジトリ内で閲覧できます。Pagesに掲載しないことは秘密保持を意味しません。
