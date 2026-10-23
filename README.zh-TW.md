# formosa-ledger

[![tests](https://img.shields.io/badge/tests-passing-brightgreen)](.github/workflows/test.yml)
[![python](https://img.shields.io/badge/python-3.10%2B-blue)](pyproject.toml)
[![license: AGPL-3.0](https://img.shields.io/badge/license-AGPL--3.0-blue)](LICENSE)

一套**台灣稅法規則引擎**：把稅法編成可引用的規則，同一串交易用兩種準則各過帳一次——一套走財務會計準則、一套走稅法——產出永遠會 balance 的資產負債表與損益表，兩個視圖的差異由規則自動產生，不靠人工逐筆塞。複式記帳是它的機制；把台灣稅法編成確定性、可稽核的規則集，才是它的重點。

English: see [README.md](README.md)。

---

## 這是什麼

- 一套針對台灣一人公司／小工作室的**稅法規則引擎（reference engine）**：複式過帳、會計科目表、直線法折舊、期初建帳、財報與稅務兩個報表視圖。
- **規則驅動的雙視圖。** 同一份帳，對銀行出一張 GAAP 格式的資產負債表，對國稅局出一張稅法格式的資產負債表。兩者的差異（例如單價 ≤ 8 萬的設備在財報帳資本化、在稅務帳一次列費用）來自一條有法源、可查證的規則，不來自逐筆交易的單邊標記。
- **由結構保證正確。** 資產 ＝ 負債 ＋ 權益由結構成立（每筆分錄借貸平衡，試算表恆平衡），而且這條鐵律用數千組亂數帳本做模糊測試驗證。
- **零執行期依賴。** 引擎本體只用 Python 標準庫。

## 這不是什麼

- **不是報稅軟體。** 它不申報，也不保證任何稅率或門檻仍屬現行。稅法會變，任何數字在採信前請自行核對現行法規。
- **不是完整 ERP。** 沒有開票 UI、沒有進銷存、沒有多幣別、沒有現金流量表。它是會計核心，不是外面那層產品。
- **未經審計或簽證。** 這是一份把設計理由寫清楚的參考實作（見 ADR），不是簽證級套裝軟體。

## 設計成 AI 諮詢的底座

一個回答稅務問題的語言模型，不該自己編數字。這顆引擎把數字確定性地算出來——每個數字追得回一筆分錄、每條規則追得回一條法條——讓模型的工作是解釋與引用，而不是猜。引擎負責「對」，模型負責「順」。零執行期依賴、零對外網路呼叫，代表它能直接補進這個角色，不用拉框架、也不 phone-home。

## 工程亮點

真正值得看的決策寫成了架構決策紀錄（ADR），放在 [`docs/adr/`](docs/adr/)：

- **[雙視圖沒有造假向量](docs/adr/0001-no-fabrication-vector-in-dual-view.md)**：為什麼不做「這筆只給銀行看」的逐筆旗標，以及股東提領如何從結構上被擋著永遠不能變成資產。
- **[As-of 快照語義](docs/adr/0002-as-of-snapshot-semantics.md)**：已送件的報表如何維持凍結，而帳本持續演進——靠的是事件帶日期，不是改資料列。
- **[會計鐵律的模糊測試](docs/adr/0003-property-based-fuzzing-of-invariants.md)**：每次跑 4,000 組亂數帳本，每條會計恆等式都驗。
- **[稅法即規則引擎](docs/adr/0004-tax-law-as-a-rule-engine.md)**：哪些條文編進引擎（附法條引用），哪些刻意留給使用者。
- **[對抗式審查抓到的 bug](docs/adr/0005-bugs-found-by-adversarial-review.md)**：兩顆「帳平但錯」的缺陷（稅務視圖雙重折舊、折舊月中啟用 off-by-one），怎麼抓到、怎麼修，以及釘住它們的回歸測試。

引擎採 spec-first 開發，再用對抗式多代理審查加固：一個立場相反的審查者，任務只有一個，就是找出那種「帳平、卻與事實不符」的輸出。

## 快速上手

```bash
git clone <this-repo> formosa-ledger
cd formosa-ledger
pip install -e .
python examples/demo.py
```

`examples/demo.py` 會建一組虛構一人公司的帳，印出財報帳與稅務帳兩個視圖的資產負債表與損益表：同一筆設備採購，一個視圖資本化、另一個視圖列費用，兩本帳都平衡。

跑測試：

```bash
pip install -e ".[orm]"     # orm extra 會裝 SQLAlchemy，供 service 示例的測試使用
python -m unittest discover -s tests -t .
```

### 使用引擎

核心是純函式，操作單純的 dataclass：

```python
from formosa_ledger.posting import AccountingEvent, posting_lines
from formosa_ledger.ledger import aggregate, balance_sheet

events = [
    AccountingEvent(kind="capital", amount=1_000_000),
    AccountingEvent(kind="income", amount=88_600, category="line_a", collected=True),
    AccountingEvent(kind="equipment", amount=42_350, asset_choice="CAPITALIZE",
                    asset_account="1612", payment_source="BANK"),
]

lines = []
for ev in events:
    lines.extend(posting_lines(ev, view="financial"))

bs = balance_sheet(aggregate(lines))
assert bs["balanced"]           # 資產 ＝ 負債 ＋ 權益，由結構保證
```

要不要接資料庫是選配。`formosa_ledger/service.py` 是把純引擎接上 SQLAlchemy ORM 的示例層，需要 DB 時才 import（`pip install "formosa-ledger[orm]"`）。換成你自己的 model 也可以，引擎只 duck-type 它讀到的欄位。

## 零依賴

引擎核心不 import 任何標準庫以外的東西（`dataclasses`、`enum`、`datetime`）。沒有 pandas、沒有 numpy、沒有框架。Python 3.10 以上就能跑，幾秒裝完，除了它自己沒有別的東西要維護跟版。SQLAlchemy 是選配 extra，只有 ORM 示例會用到。

## 授權

採 **AGPL-3.0-only** 授權（見 [LICENSE](LICENSE)）。若你把修改過的版本當網路服務運行，AGPL 要求你向使用者提供對應的原始碼。

若 AGPL 條款不適用你的情境（例如嵌入閉源產品或 SaaS），另有**商業授權**可洽：**max@coreawakening.ai**。

---

*Extracted from an internal production accounting system running since April 2026.*
