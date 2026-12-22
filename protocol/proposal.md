# 研究テーマ提案シート：「週4日勤務（給与維持型）」は本当に生産性と健康を両立するのか？

* **ID**: `006`
* **作成日**: 2026年12月23日
* **ステータス**: `spun-out`（個別リポジトリ移行完了）
* **スピンアウト先リポジトリ**: [`netch-git/four-day-workweek-meta`](https://github.com/netch-git/four-day-workweek-meta)
* **前提条件**: **追加アンケート・独自実験・有料DBは一切不要**（0円運用可能な多層メタ分析＋国際労働統計パネル統合解析）
* **基本ルール**: [`netch-git/paper-template`](https://github.com/netch-git/paper-template) 準拠

---

## 1. 仮タイトルと投稿候補ジャーナル（個人単著・追加費用0円前提）

* **仮タイトル（日本語）**：「週4日勤務（給与維持型）」は本当に生産性と健康を両立するのか？―総労働時間削減 vs. 圧縮勤務の分岐を検証する多層メタ分析と国際労働統計パネルの統合解析
* **仮タイトル（英語）**：*Does Pay-Preserving Work-Time Reduction Improve Well-Being Without Sacrificing Output? A Multilevel Meta-Analysis Separating Hour Reduction from Compressed Schedules, Integrated with OECD and Eurostat Hours-Worked Panels*

| ジャーナル名（出版社） | 方法論・スコープ適合性 | 出版形態・APC目安 |
| :--- | :--- | :--- |
| **Human Resource Management Journal** / **New Technology, Work and Employment**（Wiley） | 労働時間制度改革、ウェルビーイング、職場のジェンダー・不均質性を扱う実証・レビュー論文と好相性。 | **ハイブリッド**（購読型は **APC 0円**） |
| **Work, Employment and Society**（SAGE） | 給与維持型4日勤務の持続可能性や「無償の残業・家事負担への転嫁」といった制度的帰結を議論する研究に適合。 | **ハイブリッド**（購読型は **APC 0円**） |
| **Management Review Quarterly**（Springer） | Campbell (2024) の先行システマティックレビューが掲載された誌面であり、その定量メタ分析化・拡張として直接位置づけられる。 | **ハイブリッド**（購読型は **APC 0円**） |

（※APCや最新のOA規定・AI利用開示ポリシーは投稿前に各誌の公式Author Guidelinesで確認すること。）

---

## 2. 新規性・リサーチギャップ、RQと仮説モデル

### リサーチギャップと新規性
1. **「総時間の削減（例：40→32時間）」と「圧縮勤務（例：40時間を4日に詰める）」の未分離**：メディアや推進団体の報告では週4日勤務が好意的に語られがちだが、学術レビュー（Campbell, 2024）では生産性や長期持続性への影響は未確定と指摘されている。
2. **無償残業・家事負担転嫁の盲点**：近年6か国・141組織の大規模トライアル（Fan et al., 2025）がバーンアウト軽減・睡眠改善・疲労低減を報告した一方、自己選択で参加した英語圏の中小企業が中心という限界がある。また、労働時間を減らしても無償残業が増えてメンタルヘルスが改善しない事例（Seibt & Kreuzfeld, 2023）や、ジェンダー間のケア労働負担差の指摘もあり、国別の標準労働時間水準（OECD / Eurostat）と突合した定量統合が求められている。

### リサーチクエスチョン（RQ）
* **RQ1（制度設計による効果差）**：週4日勤務介入におけるバーンアウト・職務満足・メンタルヘルス・離職意図・生産性の効果量（Hedges' $g$）は、「給与維持型の総時間削減（30–35時間）」と「総時間維持の圧縮勤務（4×10時間）」で有意に異なるか。
* **RQ2（削減幅と減衰効果）**：週当たりの実労働時間削減幅（1–4時間 vs. 5–7時間 vs. 8時間以上）および介入後の追跡期間（6か月以内 vs. 1年以上）は、効果量の大きさと持続性を規定するか。
* **RQ3（国別ベースライン労働時間との交互作用）**：各研究実施国の通常平均労働時間（OECD / Eurostat `lfsa_ewhun2`）が高い国ほど、時短介入によるウェルビーイング改善幅は大きいか（あるいは未払残業への漏出が起きるか）。

### 主要仮説
* **H1**：給与維持型の総時間削減はバーンアウト低下・職務満足向上に正の効果を示すが、総時間維持の圧縮勤務では疲労・時間圧迫により効果が小さくなるか負に転じる。
* **H2**：生産性指標の正の効果は自己報告指標で大きく、客観的指標（売上・処理件数等）では無効果または小幅にとどまる。
* **H3**：ベースラインの年間・週間労働時間が長い国・業種ほど、制度導入時の改善余地が大きい一方、業務負荷再設計を伴わない場合は隠れ残業による相殺が生じる。

---

## 3. オープンデータ × メタ分析のデータ設計

### オープンデータ（すべて無料公開・CSV/API取得可）

| データセット名（提供機関） | 識別子 / 公式参照 | 観測単位・主要変数 |
| :--- | :--- | :--- |
| **OECD: Average annual hours actually worked per worker** | `OECD.ELS.SAE,DSD_HW@DF_AVG_ANN_HRS_WKD`（[OECD Data Explorer](https://data-explorer.oecd.org/)） | OECD加盟国・主要国の年次実労働時間パネル（SDMX REST API取得可）。一次研究の実施国×年のベースライン労働時間として結合。 |
| **Eurostat: Average usual weekly hours worked in the main job (`lfsa_ewhun2`)** | DOI: [`10.2908/lfsa_ewhun2`](https://doi.org/10.2908/lfsa_ewhun2) | 欧州各国の年次平均通常週間労働時間（2008–2026年、産業・雇用区分別）。メタ回帰の産業・国ベースライン調整変数として利用。 |

### メタ分析設計（PRISMA 2020準拠・0円運用）
* **検索データベース**：OpenAlex API、Semantic Scholar、PubMed/PMC、Crossref、J-STAGE、arXiv/SocArXiv（有料DB非アクセスによる限界は Limitations に明記）。
* **英語検索クエリ例**：
  ```text
  ("four-day workweek" OR "4-day work week" OR "work time reduction" OR "reduced working hours" OR "compressed workweek")
  AND
  ("well-being" OR "burnout" OR "job satisfaction" OR "productivity" OR "turnover" OR "mental health")
  AND
  ("trial" OR "intervention" OR "quasi-experimental" OR "pre-post" OR "longitudinal")
  ```
* **組み入れ基準**：(1) 2000–2026年公表の実証介入・比較研究（RCT・準実験・介入前後比較）、(2) 雇用労働者を対象とし、給与維持の有無・総時間削減か圧縮勤務かの判別が可能、(3) 効果量（Hedges' $g$ または平均・SD・$t$/$F$値）と標本サイズ $N$ が報告されていること。
* **除外基準**：質的インタビューのみ、推進団体の未査読プレスリリースのみ（ただし感度分析用の灰色文献比較としては別集計可）、同一トライアルの重複論文。

---

## 4. 統計解析プロトコル（Python / R 再現設計・Colab CPU対応）

1. **アウトカム分離型の3水準メタ分析（R `metafor` + `clubSandwich`）**
   * 効果量は Hedges' $g$ に統一し、「ウェルビーイング・バーンアウト系」「職務満足・離職意図系」「生産性（自己報告 vs. 客観指標）」を分離して REML 推定＋CR2 補正を実施。
   * 同一組織・同一トライアル内の複数時点・複数指標の相関誤差を調整。
2. **設計タイプ・追跡期間・測定方法のメタ回帰**
   * モデレーターとして `schedule_type`（総時間削減 vs. 圧縮勤務）、`pay_maintained`（給与維持有無）、`hours_cut_weekly`（週削減時間）、`follow_up_months`（追跡月数）、`outcome_source`（自己報告 vs. 客観指標）、`selection_type`（任意参加 vs. 制度義務化）を投入。
   * $Q$ 検定、水準別 $I^2$、$\tau^2$、95%予測区間、Contour-enhanced Funnel Plot、多層 Egger 検定、Selection Model を報告。
3. **マクロ労働時間パネルとのクロスレベル結合**
   * 各研究の実施国×年に OECD 実労働時間および Eurostat `lfsa_ewhun2` を結合し、国レベルの長時間労働度と介入効果量の関係を検証。

---

## 5. 裏取り済みの主要先行研究（APA第7版準拠）

1. Campbell, T. T. (2024). The four-day work week: A chronological, systematic review of the academic literature. *Management Review Quarterly*, *74*(3), 1791–1807. https://doi.org/10.1007/s11301-023-00347-3
2. Fan, W., Schor, J. B., Kelly, O., & Gu, G. (2025). Work time reduction via a 4-day workweek finds improvements in workers' well-being. *Nature Human Behaviour*, *9*(10), 2153–2168. https://doi.org/10.1038/s41562-025-02259-6
3. Seibt, R., & Kreuzfeld, S. (2023). Working time reduction, mental health, and early retirement among part-time teachers at German upper secondary schools—A cross-sectional study. *Frontiers in Public Health*, *11*, Article 1293239. https://doi.org/10.3389/fpubh.2023.1293239

---

## 6. 想定される査読者の指摘と事前対策

* **「任意参加トライアル（自己選択バイアス）が多く、効果が過大評価されないか？」**
  → 任意参加（Opt-in）と制度・自治体主導（Policy/Mandatory）および対照群の有無（RCT/DiD vs. 単群前後比較）でサブグループ比較を行い、効果の減衰幅をそのまま主要知見として示す。
* **「客観的生産性データの件数が少なく、統計的検出力が不足しないか？」**
  → 自己報告指標と客観的指標を無理に統合せず、$k$ 数と95%予測区間を並記したうえで、客観的生産性については「現時点のエビデンスは限定的である」と明確に線引きする。
* **「個人単著でのスクリーニング客観性は確保されているか？」**
  → OSFで検索式・コーディング表を事前登録し、AI補助の一次判定＋著者本人の全件目視監査＋2週間間隔の再コーディング一致率（Intra-rater reliability）を報告。AIツールの利用範囲は投稿誌ポリシーに沿って簡潔に開示する。

---

## 7. 最初の一歩（今週着手できる3ステップ）

- [ ] **マクロデータ取得**：OECD 実労働時間パネル（SDMX/CSV）と Eurostat `lfsa_ewhun2` をダウンロードし、ISO3国コード×年次のマスター表を作成する。
- [ ] **先行レビューとの照合シート作成**：Campbell (2024) の収録論文を起点に、`schedule_type`（削減 vs. 圧縮）・`pay_maintained`・`outcome_source`（主観 vs. 客観）のフラグ列を設計する。
- [ ] **パイロット抽出（15–20本）**：OpenAlex API で上記クエリを回し、Fan et al. (2025) を含む2020–2026年の定量研究15–20本を試験抽出して効果量変換の欠損率を確認する。
