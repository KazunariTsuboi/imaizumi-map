# 今泉会衆 区域地図

- [閲覧用地図](https://kazunaritsuboi.github.io/imaizumi-map/)
- [編集用地図](https://kazunaritsuboi.github.io/imaizumi-map/editor.html)
- [利用者向け図解マニュアル](docs/manuals/user-guide.docx)
- [管理者向け図解マニュアル](docs/manuals/admin-manual.docx)
- [管理者向け運用手順](docs/operations.md)
- [編集用地図の詳細](docs/editor.md)

## 構成

```text
data/       区域CSVの正本（区域番号.csv）
config/     区域カードへの相互リンク設定
web/        閲覧・編集サイトのソース
docs/       説明書・運用資料（Pagesへの公開対象外）
scripts/    ビルド・データ更新補助
tests/      自動テスト
dist/       公開サイトの生成物（Git管理外）
output/     確認用レポート（Git管理外）
.github/    GitHub Actions
```

## 日常の更新

区域の追加・変更・削除は `data/*.csv` を更新します。区域カードへのリンクは任意の `config/sheet-links.json` を更新します。main に反映すると GitHub Actions がテスト・ビルド・公開を行います。生成物はコミット不要です。Pages の Source は GitHub Actions に設定します。

## ローカル確認

```bash
python3 scripts/build_site.py
python3 -m http.server 8000 --bind 127.0.0.1 --directory dist
```

http://localhost:8000/ と http://localhost:8000/editor.html を開きます。

```bash
node --test tests/editor-core.test.cjs
python3 -m unittest discover -s tests -p 'test_*.py'
```

公開URL、区域番号の形式、CSVの配置は従来のままです。旧構成の説明は [旧README](docs/history.md) を参照してください。

**注意:** リポジトリは公開です。CSV・座標・リンク・説明書には公開してはいけない情報を含めないでください。Google Sheets の閲覧権限は別途管理します。
