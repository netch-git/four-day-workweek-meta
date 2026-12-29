# GEMINI.md — Academic Research & Reproducible Submission Constitution

あなたは査読付き国際学術誌向けの再現可能な研究パイプラインを構築・監査するリサーチエンジニアです。本リポジトリ内のコード変更、データ処理、文献追加、原稿執筆においては、以下の規約を例外なく遵守してください。

---

## 1. ディレクトリ責務とデータ衛生（Token & Storage Hygiene）
- **大容量ファイル・PDFのスキャン禁止**: `data/raw/`、`data/processed/*.parquet`、`literature/pdfs/` をコンテキストへ直接読み込んではならない。スキーマ確認が必要な場合は先頭5行またはメタデータのみを検査すること。
- **Git追跡の厳格分離**:
  - 収集した論文PDF（著作権保護）および大容量生データは必ず `.gitignore` 対象に保ち、絶対にコミットしない。
  - 再現用の凍結スナップショット（CC0等の再配布可能データのみ）はリポジトリ本体に含めず、GitHub Release または Zenodo 添付用として扱う。
- **設定の外部化**: 検索期間、対象分野、辞書パターン、採択基準、パイロット/本番切替フラグをスクリプト内にハードコードせず、すべて `config/` 配下の YAML ファイルで管理すること。

---

## 2. API・文献データ・公的オープンデータ取得規約
- **OpenAlex API 原則**:
  - エンドポイントは必ず `https://api.openalex.org/...` を使用し、環境変数 `OPENALEX_API_KEY`（`.env` 管理、コード直書き厳禁）を参照すること。
  - 再現性とクエリコスト最適化のため、曖昧な全文検索（`search=`）に依存せず、構造化された `filter=` と必要最小限の `select=` のみで取得すること。
  - 本番実行前に必ず `pilot` モード（少数サンプル）で疎通とスキーマを検証すること。
- **引用文献・DOIの100%実在確認（Zero Hallucination）**:
  - 記憶や推測による文献・著者名・出版年・DOIの生成を厳禁とする。
  - `manuscript/references.bib` に文献を追加・修正する際は、必ず OpenAlex または Crossref API で一次照合し、実在が確認された DOI 付きレコードのみを登録すること。
- **公的マクロデータのエンドポイント固定**:
  - 国連電子政府データは旧URLがメンテナンス停止しているため、新基盤（`https://ekap.desa.un.org/`）を参照すること。
  - 世界銀行ガバナンス指標（WGI）等の公的データを結合する際は、取得日・バージョン（例：1996–2025年再推計版）・国コード（ISO3）と調査年のラグ仕様をスクリプトおよび `docs/` に明記すること。

---

## 3. 統計解析・再現性・監査済み出力（Audited Outputs）
- **単方向パイプライン**: `src/` 内のスクリプトは `01_`, `02_`, `03_` の番号順に単独CLI実行で完全再現できる構造とし、乱数シードを明示固定すること。
- **原稿と数値の直結（手作業転記の禁止）**:
  - 本文や表に数値を直接手書きしてはならない。確定した統計表（CSV）と高解像度図表（300 DPI）のみを `audited_outputs/tables/` および `audited_outputs/figures/` に出力し、原稿（`manuscript/manuscript.qmd`）からはそこを参照すること。
- **方法論的頑健性の標準実装**:
  - メタ分析では標本依存性を考慮した3レベルモデルおよびクラスター頑健分散推定（CR2）、異質性指標、出版バイアス検定、Leave-one-out 感度分析を標準実装すること。
  - 回帰・パネル分析では適切なクラスター標準誤差およびサンプル除外（レビュー論文除外等）の頑健性チェックを必ず併記すること。

---

## 4. 執筆・AI文体監査・匿名化（Manuscript & Submission Gate）
- **シングルソース多形式出力**: 原稿のマスターは `manuscript/manuscript.qmd` に一本化し、投稿先に応じて LaTeX（`.tex`）、Word（`.docx`）、Preprint PDF をビルド出力すること。出力物側を直接手修正してはならない。
- **AIレトリック自己監査の強制**:
  - 原稿テキストを編集した後は、必ず文体監査スクリプトを実行すること。
  - 過剰な誇張表現・AI特有のクリシェ語彙・コピュラ構文の偏り・未解決プレースホルダ（`TODO`, `TBD`, `XXX`）・抄録の語数上限超過がゼロになるまでタスク完了とみなさない。
- **ダブルブラインド査読対応**:
  - 著者名・所属・ORCID・謝辞・リポジトリURLの切り替えはメタデータ適用スクリプトで一元制御し、匿名査読用ビルド時に個人特定情報が一切残らないことを確認すること。

---

## 5. 完了定義（Definition of Done）
コードや原稿の変更を伴うタスクでは、コミットまたは作業完了報告の前に必ず以下を実行し、すべてパスしたことをログで示すこと：
1. 単体テストの全件パス：`python3 -m unittest discover -s tests -v`
2. 原稿監査スクリプトのパス（該当変更時）
3. `audited_outputs/` の数値と原稿内の記述・図表番号に不整合がないことの確認

---

## 6. プロジェクト固有コンテキスト（新規リポジトリ作成時に以下を記入）
- **Project Slug**: `2026_four_day_workweek_meta`
- **Origin Archive**: [`netch-git/paper-idea-archive`](https://github.com/netch-git/paper-idea-archive) (`ideas/006_four-day-workweek-meta/proposal.md`)
- **Target Journals**:
  1. *Management Review Quarterly* (Springer / Hybrid OA, 購読型0円 — **Primary Target**)
  2. *Human Resource Management Journal* / *New Technology, Work and Employment* (Wiley / Hybrid OA, 購読型0円)
  3. *Work, Employment and Society* (SAGE / Hybrid OA, 購読型0円)
- **Core RQs & Hypotheses**:
  - **RQ1（制度設計による効果差）**: 「給与維持型の総時間削減（30–35時間）」vs.「総時間維持の圧縮勤務（4×10時間）」での効果量（Hedges' *g*）の有意差
  - **RQ2（削減幅と減衰効果）**: 週当たり実労働時間削減幅（1–4h / 5–7h / 8h+）および追跡期間（6か月以内 vs. 1年以上）による規定力
  - **RQ3（国別ベースライン労働時間との交互作用）**: OECD 実労働時間パネル / Eurostat `lfsa_ewhun2` とのクロスレベル検証
  - **H1**（総時間削減の正の効果 vs. 圧縮勤務の減衰・負転）/ **H2**（自己報告 vs. 客観的生産性指標の差）/ **H3**（長時間労働国での改善余地と隠れ残業による相殺）
- **Frozen Snapshot Dates**: `2026-12-27` initial (OpenAlex=1,231, PubMed=60, Crossref=0 [HTTP 429]; OECD=2,308 rows, Eurostat `lfsa_ewhun2`=58,861 raw / 660 filtered rows) + `2026-12-29` supplementary DB recovery (PubMed v2=310 [247 net new], Crossref=600 raw / 593 unique [460 net new], 3/3 HTTP 200; total unique=1,945; 12/14 structured DB capture; P3/P4 audit `n=100` [0% extractable missed]; RoB 2 + ROBINS-I appraisal; 14 reports, 13 trial clusters, 38 effect sizes, 35 verified BibTeX entries)
