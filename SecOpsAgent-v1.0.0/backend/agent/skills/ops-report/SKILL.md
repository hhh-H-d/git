---
name: ops-report
description: >
  安全运营报告撰写技能。将侦查与扫描结果整理为结构化运营报告。
---

# 安全运营报告 (Operations Report)

## 报告结构（必须）

```markdown
# 网络安全运营报告

## 1. 执行摘要
- 运营对象 / 时间 / 方法
- 总体风险结论
- 扫描命中数量（按严重度）

## 2. 范围与方法
- 授权范围
- 工具：互联网测绘 + fscan 扫描
- 限制与未覆盖项
- 说明：发现来自扫描器命中，未经人工二次验证

## 3. 资产概况
- 发现资产总数
- 已扫描目标数
- 关键 Web 应用摘要
- **IP 展示**：XDR/资产库若为补零格式（如 `010.100.004.101`），报告中写标准 IP（`10.100.4.101`）并注明为入库格式化

## 4. 风险统计
| 严重度 | 数量 |
| critical | n |
| high | n |
| medium | n |
| low | n |

## 5. 发现详情
（扫描命中，按严重度降序）

### 发现 1 · [HIGH] 标题
- **序号**: 1
- **严重度**: high
- **位置**: https://target/path
- **漏洞类型**: ...
- **触发条件**: ...
- **影响**: ...
- **修复建议**: ...
- **置信度**: scanner
- **PoC**: ...

## 6. 修复优先级
- P0 立即修复
- P1 近期修复
- P2 计划改进

## 机器可读发现
```json
{
  "findings": [
    {
      "index": 1,
      "severity": "high",
      "title": "...",
      "location": "https://...",
      "vuln_type": "...",
      "poc": "...",
      "remediation": "...",
      "verification": "scanner"
    }
  ],
  "excluded_findings": []
}
```
```

## 要求

- 正文收录扫描登记的发现（open/supported 均可写入）
- severity 必填：critical/high/medium/low/info
- 明确标注为扫描器结果
