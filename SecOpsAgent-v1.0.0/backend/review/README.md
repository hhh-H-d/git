# 交叉研判（Cross-Review）能力

在「扫描 → 报告」流程之间插入一道交叉研判环节，对扫描智能体产出的每条发现由复核智能体逐项质疑，再由仲裁规则裁决，降低误报、减少单一判断导致的漏报。

本能力不新增智能体角色定义，直接复用 `LLMService` 做结构化复核，仲裁规则为纯函数，存储层抽象可替换。

## 一、架构与数据流

```
扫描智能体产出 findings（列表）
        │
        ▼
ReviewService.review_findings
        │  逐条：Reviewer.review(finding) → ReviewJudgment
        ▼
arbitrator.arbitrate(finding, judgment) → ArbitrationResult
        │
        ├─ 双方认可  → ACCEPTED（进入正式报告）
        └─ 任一方不认可 → SUSPICIOUS（存疑/不采纳，记录分歧原因）
        ▼
ReviewStore.save(run)（持久化，完整链路可追溯）
```

## 二、目录结构

```
backend/review/
  __init__.py      # 模块说明
  models.py        # Pydantic 数据模型（Finding / ReviewJudgment / ArbitrationResult / ReviewRun）
  arbitrator.py    # 仲裁规则（纯函数，重点单测）
  reviewer.py      # 复核智能体（LLM 结构化复核，支持注入替换）
  service.py       # 编排：复核 → 仲裁 → 汇总 → 持久化
  store.py         # 存储抽象接口 + 默认文件实现
```

## 三、数据模型（节选）

- `Finding`：扫描发现（对齐 `findings.json`，含 `severity/title/location/vuln_type/poc/remediation/verification`）。
- `ReviewJudgment`：复核判断（`accepted` / `challenge_points` / `evidence` / `confidence`）。
- `ArbitrationResult`：仲裁结果，保留完整研判链路（`scan_conclusion` + `review_judgment` + `rounds`）。
- `ReviewRun`：一次研判运行（含逐条结果与采纳/存疑统计）。

## 四、仲裁规则

| 扫描方 | 复核方 | 结果 |
|--------|--------|------|
| 认可 | 认可 | `accepted`（采纳） |
| 认可 | 不认可 | `suspicious`（存疑，记录质疑点） |
| 不认可 | 认可 | `suspicious`（存疑） |
| 不认可 | 不认可 | `suspicious`（存疑） |

规则位于 `arbitrator.py`，无 LLM 依赖。

## 五、RESTful 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/review/trigger` | 触发复核：`{"findings": [...], "job_id": "...", "rounds": 1}` |
| GET | `/api/review/{review_id}` | 获取一次研判结果 |

示例：

```bash
curl -X POST http://localhost:8000/api/review/trigger \
  -H "Content-Type: application/json" \
  -d '{"findings":[{"index":1,"severity":"high","title":"SQL注入","location":"https://x/login"}]}'
```

## 六、接入方式

### 1. 自动接入（默认开启）

`/ops/run` 主流程在解析发现后自动执行交叉研判，采纳项进入 `findings`，存疑项归入 `excluded_findings` 并附 `excluded_reason` 与 `review_evidence`。

可通过环境变量关闭：

```bash
SECOPS_REVIEW_ENABLED=0
```

### 2. 独立调用

```python
from review.service import get_review_service
from review.models import Finding

svc = get_review_service()
run = svc.review_findings([Finding(index=1, severity="high", title="...")])
```

## 七、存储抽象

`ReviewStore` 为抽象接口，默认 `FileReviewStore` 写入 `data/reviews/{id}.json`；实现自定义类即可替换后端。

## 八、扩展点

- **多轮质疑**：`ReviewTriggerRequest.rounds` 已预留；`ArbitrationResult.rounds` 承载多轮链路，扩展 `Reviewer.review` 传入历史判断即可。
- **分层解释（能力二）**：将在后续轮次新增 `explainer.py` 与 `/api/review/{id}/report` 接口，数据模型字段已按「结论层/通俗层/技术层」预留扩展空间。

## 九、测试

```bash
cd backend
python -m pytest tests/test_review.py -v
```

覆盖仲裁规则（双方认可 / 单方不认可 / 扫描方不认可 / 多轮链路）、模型构造与存储往返。
