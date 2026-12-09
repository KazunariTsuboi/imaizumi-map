# 区域カードと区域地図の連携 — GAS保存・運用マニュアル

今泉会衆 区域地図 | 管理者・引き継ぎ担当者向け | 2026-12-09

この文書は、リファクタリング後の `imaizumi-map` のディレクトリ構成を前提とする。GAS（Google Apps Script）を使って、Googleスプレッドシートの区域カードと区域地図の相互リンクを維持する手順を説明する。

## 1. 連携の全体像

```text
   Googleスプレッドシート                区域地図（GitHub Pages）
   ┌──────────────────┐                  ┌──────────────────────┐
   │ 区域カード 2-1-1 │ ── C1のリンク ─→ │ #area=2-1-1 の地図  │
   │                  │ ←─ 区域カード ── │ 「区域カード」リンク │
   └──────────────────┘                  └──────────────────────┘
          ↑ GASで設定                          ↑ 自動公開
          │                                    │
          └─ C1リンク設定用GAS                 │
                                               │
   逆リンク出力用GAS → sheet-links.json → config/ に保存 → Git push
```

| 処理 | 役割 | 実行先 |
| --- | --- | --- |
| C1リンクの設定 | 区域カードから個別区域地図を開く | Google Apps Script |
| 逆リンクの出力 | 地図から対応する区域カードを開くための一覧を生成 | Google Apps Script |
| リンク一覧の公開 | JSONを公開用 `dist/` にコピー | GitHub Actions |

GASは管理者が必要なときに手動実行する。日常の地図閲覧では実行不要。CSVを変更しただけでGoogle側のカードが自動編集されることはなく、逆リンクの公開はGitへの反映が必要である。

## 2. ソースコードの保存場所

以下の構成を推奨する。既存のGASをそのまま取り出し、設定値を除いたソースを保存することから始める。

```text
imaizumi-map/
├── config/
│   └── sheet-links.json             # 逆リンク一覧（公開用の設定）
├── docs/
│   ├── gas-operations.md            # この文書
│   └── operations.md                # 全体の管理マニュアル
├── scripts/
│   ├── gas/
│   │   ├── update-map-links.gs       # C1リンク設定用（推奨ファイル名）
│   │   └── export-sheet-links.gs    # 逆リンク出力用
│   └── build_site.py
├── data/                            # 区域CSVの正本
├── web/                             # 画面ソース
└── dist/                            # 自動生成（Git管理外）
```

### 初回の保存

1. 現在運用しているGoogle Apps Scriptプロジェクトを [script.google.com](https://script.google.com/) から開く。
2. C1設定用、逆リンク出力用の各 `.gs` ファイルの内容を確認し、VS Codeなどのテキストエディターにコピーする。
3. リポジトリのルートで `mkdir -p scripts/gas docs` を実行し、上図の場所にUTF-8で保存する。複数のファイルに依存している場合は、それらも同じプロジェクト単位で保管する。必要なら実際の `appsscript.json` も確認の上で保管する。
4. 実際のフォルダID、カードファイルID、認証情報、担当者固有の情報を公開用のソースから除く。Google側の実行プロジェクトには設定を残す。設定の空欄化によって処理が意図せず全Driveを対象にしないことも確認する。
5. `git diff` で内容を確認してコミットする。既存のGoogle側コードを、Gitに保存するためだけに作り直す必要はない。

> **ソースをGitに保存しただけではGASの実行環境は更新されない。** 当面は手動コピーで同期する。変更後はGitのコミットを記録し、Google側で保存・実行確認する。GitHub ActionsからのGAS自動実行やclaspによる同期は現行運用には導入しない。

### 設定の管理

現行スクリプトの設定が定数として記載されている場合、公開するコピーだけは値を空欄や例示値に置き換える。実行時には管理者がGoogle側で設定する。将来コードを対応させる場合は `PropertiesService.getScriptProperties()` を利用し、GASの「プロジェクトの設定」→「スクリプト プロパティ」にフォルダID等を保持できる（現行コードにこの仕組みが実装済みという意味ではない）。

`MAP_BASE` / `BASE_URL` は次の公開URLを使用する。

```text
https://kazunaritsuboi.github.io/imaizumi-map/
```

カードの実ファイルID、フォルダID、GASプロジェクトID、設定内容の控えは、権限を制限した引き継ぎ資料に保管する。公開Gitには追加しない。`.clasp.json` や認証用ファイルもコミットしない。

## 3. C1に地図リンクを設定する

### 事前確認

- 追加・改名した区域のCSVが `data/` に反映され、GitHub Pagesの最新版で区域が開けること。
- 対象カードのシートタブ名が区域番号と対応していること（例: `2-1-1`）。
- 対象スプレッドシートに編集権限があること。
- 実行前に必要なカードの版履歴・バックアップを確認すること。

### 実行手順

| 順番 | 操作 | 確認事項 |
| --- | --- | --- |
| 1 | Google Apps Scriptを開く | C1設定用のプロジェクトを選択 |
| 2 | 設定欄を確認 | 対象フォルダまたはファイルID、C1、上書き設定 |
| 3 | プレビュー関数を選択して「実行」 | 書き込み予定・対象外・重複・エラーをログで確認 |
| 4 | 内容に問題がなければ実行関数を選択 | 初回のみ必要な権限を確認して承認 |
| 5 | 実行ログを確認 | 変更件数、スキップ件数、エラー件数 |
| 6 | 実際のカードを開く | C1から正しい区域地図が開くことを確認 |

以前提供したコードには、次の2系統がある。実際にGASに保存されている版に合わせて使用し、両方を無条件に実行しない。

| 版 | 確認だけ行う関数 | 書き込む関数 | 主な設定・特徴 |
| --- | --- | --- | --- |
| フォルダ指定・後の提案版 | `preview()` | `execute()` | `CONFIG.FOLDER_ID`、`BASE_URL`、`TARGET_CELL: "C1"`、`OVERWRITE: false`。HYPERLINK数式を用いる方式。 |
| ファイルID指定・初期版 | `previewCardLinks()` | `applyCardLinks()` | `CARD_FILE_IDS`、`MAP_BASE`。既存のC1文字列・書式を保持してRichTextリンクを付ける方式。 |

初期版はC1に数式、別の既存リンク、空欄・非文字列がある場合や、区域番号が重複している場合はスキップする。結合セルについても先頭位置を確認する。後の提案版は上書き設定と現在のコードを確認すること。どちらも公開地図の `catalog.json` に存在する区域を照合して処理する設計である。

C1の表示内容を保持したいカードでは、RichText方式が適している。既存リンクがある場合は、上書きスイッチを安易に有効にせず、対象カードと旧リンクを確認する。

設定されるURLの例：

```text
https://kazunaritsuboi.github.io/imaizumi-map/#area=2-1-1
```

ログでエラーやスキップが見つかった場合は、実行済みのカードも確認する。一括処理が途中で停止しても、すでに行われた変更が自動的に取り消されるとは限らない。

## 4. 地図から区域カードへ戻るリンクを更新する

逆リンク出力用GASでは、区域番号とスプレッドシート内の各シートへの直接URLを対応付ける。

### 4.1 GASの実行

1. 逆リンク出力用のGAS（以前の提案では `export-sheet-links.gs`）を開く。
2. `SHEET_LINK_EXPORT` の `FOLDER_IDS`（対象フォルダの一覧）、`RECURSIVE`（下位フォルダを含めるか）、`OUTPUT_NAME`（`sheet-links.json`）を確認する。
3. 関数 `exportSheetLinks()` を選択して実行する。
4. 実行ログで対象の件数、重複、エラー、出力ファイルの場所を確認する。重複区域番号がある場合は、以前の提案版では出力を中止する設計である。原因を解消して再実行する。
5. 実際の出力先から `sheet-links.json` をダウンロードする。複数の同名ファイルがある場合は更新日時・内容を確認する。既存コードにより出力先が異なる可能性があるため、実行ログとコードを確認する。

### 4.2 JSONの形式

```json
{
  "version": 1,
  "links": {
    "2-1-1": "https://docs.google.com/spreadsheets/d/EXAMPLE_ID/edit#gid=123",
    "2-1-2": "https://docs.google.com/spreadsheets/d/EXAMPLE_ID/edit#gid=456"
  }
}
```

上記は説明用のダミー値。実データに置き換える。区域番号がキー、GoogleスプレッドシートのシートURLが値である。`gid` は各シートタブを指す。地図の逆リンク読み込み処理は `version: 1` と所定のURL形式を使用する。

### 4.3 Gitに反映する

リファクタリング後の配置先は **`config/sheet-links.json`**。旧構成の `docs/sheet-links.json` には置かない。

リポジトリのルートで、最新のmainを取得して専用ブランチを作る（既存の未コミット変更がある場合は先に整理）。

```bash
git status --short
git switch main
git pull --ff-only
git switch -c update/sheet-links
```

新しいJSONを `config/` に置く。以下のダウンロード先は環境に合わせて変更する。

```bash
cp ~/Downloads/sheet-links.json config/sheet-links.json
python3 -m json.tool config/sheet-links.json >/dev/null
git diff --stat
git diff -- config/sheet-links.json
python3 scripts/build_site.py
```

`json.tool` はJSONの構文確認であり、カードの権限やリンク先の正しさまで検証するものではない。下の追加確認も行う。

```bash
python3 - <<'PY'
import json, re
from pathlib import Path

def unique_pairs(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError(f'重複キー: {k}')
        obj[k] = v
    return obj

raw = Path('config/sheet-links.json').read_text(encoding='utf-8')
d = json.loads(raw, object_pairs_hook=unique_pairs)
assert d.get('version') == 1 and isinstance(d.get('links'), dict)
areas = {a['a'] for a in json.loads(Path('dist/catalog.json').read_text(encoding='utf-8'))['areas']}
links = d['links']
invalid = [a for a,u in links.items() if not re.fullmatch(r'\d+(?:-\d+)+',a) or not isinstance(u,str) or not re.fullmatch(r'https://docs\.google\.com/spreadsheets/d/[A-Za-z0-9_-]+/edit#gid=\d+',u)]
print('リンク件数:', len(links))
print('形式不正:', invalid)
print('地図に存在しない区域:', sorted(links.keys() - areas))
print('リンクがない区域:', sorted(areas - links.keys()))
assert not invalid, '形式不正のリンクを修正してください'
PY
```

リンクがない区域や地図にない区域が意図した状態か確認し、既存のリンクが大量に消えていないことも確認する。その後、ローカルで閲覧・編集画面の逆リンクを試す。

```bash
python3 -m http.server 8000 --bind 127.0.0.1 --directory dist
```

ブラウザで `http://localhost:8000/#area=2-1-1` を開き、カードが正しいシートに遷移するか確認する。確認後、サーバーを Ctrl+C で停止する。

```bash
git add config/sheet-links.json
git diff --cached --stat
git commit -m "Update territory sheet links"
git push -u origin update/sheet-links
```

GitHubでPRを作成し、テスト・ビルドの成功後にmainへマージする。Actionsの公開成功後、実際の地図からリンクを試す。`dist/sheet-links.json` はビルドで自動生成（コピー）されるためコミットしない。JSONが存在しない場合、または選択区域に対応するキーがない場合、地図側の「区域カード」リンクは表示されない。

## 5. どのタイミングで実行するか

| 変更した内容 | CSV更新・公開 | C1設定 | JSON再生成・公開 |
| --- | --- | --- | --- |
| 地点の追加・移動・削除（同じ区域） | 必要 | 不要 | 不要 |
| 新しい区域カードとCSVを追加 | 必要 | 必要（地図公開後） | 必要 |
| 区域番号を変更 | 必要（旧CSV削除・新CSV追加） | 旧リンクを確認・更新 | 必要（旧キー削除） |
| 区域を廃止 | 必要 | 廃止カードのリンクを確認 | 必要（旧キー削除） |
| カードを別のファイルへ移す・シートを作り直す | 原則不要 | 新カードを確認 | 必要（ID・gidが変わる場合） |
| 地図の画面・説明書のみ変更 | 必要に応じて | 不要 | 不要 |

**区域追加・改名時の順序：** CSV更新 → 地図公開を確認 → C1リンク設定・確認 → 逆リンクJSON出力 → Git更新・公開確認。カードのシート名変更、既存リンクの修正も必要に応じて個別に行う。

## 6. エラーと復旧

| 症状 | 確認・対応 |
| --- | --- |
| GASを実行しても書き込まれない | プレビュー関数ではないか、編集権限、C1の既存値、スキップ理由を確認 |
| 区域が見つからない | シート名、CSVファイル名、公開中のcatalog.jsonを照合。最新デプロイの完了を確認 |
| 同じ区域が複数ある | 正しいカードを確定し、GASの対象フォルダやシート名を見直す |
| 実行時間超過・途中停止 | 実行ログを確認し、完了分を把握。対象を重複しない単位に分けて実行。逆リンク一覧は全対象分を揃え、部分的な一覧で上書きしない |
| 地図からカードを開くリンクが出ない | JSONの配置、形式、キー、デプロイの成否を確認 |
| カードへのアクセス権限がない | Google側の共有設定とログインアカウントを確認。誰でも閲覧できる設定に変更する必要はない |
| 間違ったリンクを公開した | 対象コミットをrevertし、Actionsで再公開。C1の誤更新はスプレッドシートの版履歴や控えから対象箇所だけを復旧 |

GASの一括実行にはGoogleの実行時間・サービス割り当て制限がある。521区域すべてを一度に処理できるとは限らない。公式の割り当てを確認し、同時実行や不用意な再実行を避ける。

## 7. 安全な管理と引き継ぎ

- [ ] GASの現行ソースと必要な関連ファイルをGitに保存した（公開できない設定値は除外）。
- [ ] Google側の実行プロジェクトとGit上のソースの対応を記録した。
- [ ] 後任者に必要なGASプロジェクト、Driveフォルダ、対象スプレッドシートのアクセス権を付与した。
- [ ] 後任者はプレビューで操作を確認し、対象を限定して実行できる。
- [ ] GitHubの更新権限、PR手順、Actionsの確認方法を引き継いだ。
- [ ] 個人情報、訪問記録、認証情報、非公開設定を公開リポジトリや実行ログの共有資料に含めていない。

**公開範囲の注意：** このリポジトリは公開であり、`config/sheet-links.json` のシートURLやIDも公開サイトとGit上から取得できる。URLを知ることとシートの閲覧権限は別だが、URL自体を非公開とする必要がある場合、この方式のまま公開してはいけない。GASがアクセスする区域カードの内容や個人情報をJSONに含めない。

## 8. 関連資料・確認範囲

- [区域地図](https://kazunaritsuboi.github.io/imaizumi-map/)
- [GitHubリポジトリ](https://github.com/KazunariTsuboi/imaizumi-map)
- [運用管理マニュアル](operations.md)
- [Google Apps Script: プロジェクト](https://developers.google.com/apps-script/guides/projects)
- [Google Apps Script: プロパティサービス](https://developers.google.com/apps-script/guides/properties?hl=ja)
- [Google Apps Script: 割り当て](https://developers.google.com/apps-script/guides/services/quotas?hl=ja)

本書は過去のGAS提案・初期版コード、および今回のリポジトリ再構成に基づく。現在Google上で稼働しているコードの全文・実際の出力先・権限・設定は未確認。初期保存時に実コードと照合し、使用中の関数名と手順を確定する。本書の作成ではGoogle上のコードやカード、GitHubリポジトリを変更していない。
