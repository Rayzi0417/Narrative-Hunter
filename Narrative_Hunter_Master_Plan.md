# Narrative Hunter: A-Share Narrative Trading System (Master Plan)

**Version:** 2.0 (Integrated with Gemini 3 Pro Research)  
**Last Updated:** 2026-01-26  
**Core Philosophy:** "The Human Market Legislation" —— Unifying Narrative Logic (SIRS-V) with Microstructure Verification.

---

## 1. System Vision (第一性原理)

本系统旨在 A 股市场中捕获 **"S级叙事驱动 + 资金合力确认"** 的交易机会。

- **Law 1 (Logic):** 股价上涨源动力是叙事传播的 **SIRS-V 变异模型** (不仅看传播速度，更看叙事变异与复燃)。
- **Law 2 (Confirmation):** 叙事真实性由 **"竞价抢筹"** 与 **"聪明钱流向"** 双重验证。
- **Law 3 (Execution):** 交易信号由 **"波浪阶段"** 决定，在主线叙事的**二波启动点**下重注。

---

## 2. Research & Definition Tasks (已完成核心定义)

### 2.1 The SIRS-V Model for A-Share (叙事波浪算法)

**模型核心:** 引入 `State` (状态) 与 `Variation` (变异) 变量。

**四大状态定义:**

| 状态 | 英文 | 特征 | 交易策略 |
|------|------|------|----------|
| **潜伏** | Incubation | S (易感人群) 高，但 I (热度) 低。小作文零星出现。 | 观察，不介入 |
| **爆发** | Explosion | ΔI/Δt (热度斜率) > 阈值。全网刷屏。 | 追龙头首板，快进快出 |
| **休眠** | Dormant | 热度下降，但 Sentiment (情绪值) 依然为正。主线叙事特征，区别于一日游。 | 等待，寻找二波信号 |
| **复燃** | Resurgence | 处于 Dormant 状态的叙事，出现新的 V (变异/新分支)，热度再次抬头。 | **最佳买点！盈亏比最高** |

**量化公式:**

$$N_{score} = w_1 \cdot I_{norm} + w_2 \cdot \frac{dI}{dt} + w_3 \cdot V_{tag}$$

其中：
- $I_{norm}$ = 归一化热度指数
- $\frac{dI}{dt}$ = 热度变化速率
- $V_{tag}$ = 变异标签权重 (新分支出现时加权)

---

### 2.2 Microstructure Filters (A股特色技术)

#### Call Auction Factor (竞价因子)

- 监控 **9:15-9:25** 的 "超额匹配量"。
- **买入信号:** 竞价金额 > 昨日全天成交额的 **5%** 且 高开幅度 > **2%**。

#### Limit Up DNA (涨停基因)

- 龙头股特征：**"首板烂，二板硬"** (T字板或换手板)。
- **弱转强信号:** 昨日炸板/烂板，今日高开弱转强 + 量能配合。

---

### 2.3 LLM Concept Mapping (概念映射)

**Logic:** 使用 **Chain-of-Thought (CoT)** 推理，而非关键词匹配。

**Prompt Strategy:**
```
"News -> Identify Core Technology -> Identify Supply Chain -> Match A-Share Companies"
```

**Dynamic Database:** 实时抓取同花顺/问财的 "Concept Constituents" (成分股) 作为动态知识库。

---

### 2.4 Smart Money Tracking (资金流向)

#### Divergence Index (背离指数)

当 `Narrative_Score` (叙事分) 上升，但 `Northbound_Net_Flow` (北向净流) + `Inst_Buy_Ratio` (机构买入率) 下降时 → **卖出信号**。

#### Dragon Tiger Logic (龙虎榜)

- 识别 **"顶级游资"** (如：呼家楼、六一中路) 的席位 ID。
- **策略：** 跟随顶级游资的 "首板/二板" 扫货行为。

---

## 3. Technology Stack (技术架构 v2.0)

### 3.1 Hardware & Local Compute

| 组件 | 规格 | 用途 |
|------|------|------|
| **GPU** | NVIDIA RTX 4090 D (24GB) | 本地向量化、模型推理 |
| **Vector DB** | Milvus / ChromaDB (Local) | 存储历史叙事向量，识别 "Resurgence" (二波) |
| **Embedding** | BAAI/bge-m3 | 新闻向量化 |
| **Local NLP** | Qwen2.5-14B-Int4 | 数据清洗 |
| **ML Model** | LightGBM | 竞价数据分类 (Microstructure) |

### 3.2 Connectivity

| 协议 | 用途 |
|------|------|
| **MCP filesystem** | 读写本地日志和报告 |
| **MCP fetch** | 实时网页抓取 |
| **MCP sqlite** | 结构化数据存储 |

| 数据源 | 类型 |
|--------|------|
| **AkShare** | Price / News (免费无限制) |
| **TuShare** | L2 / Basic (需积分) |
| **WxAuto** | WeChat 消息监控 (可选) |

---

## 4. Module Specifications (模块规格升级)

### Module A: The Hunter (SIRS-V Engine)

**Goal:** 计算 SIRS-V 评分，识别叙事阶段。

**Input:** Multi-source News + Social Sentiment.

**Process:**
1. Vector Clustering (Topic Generation).
2. Calculate `Infection_Rate` (I) and `Velocity`.
3. Check for **Variation**: Compare with Historical Topics in Vector DB.
   - If `similarity > 0.8` but new keywords appear → Label as **Resurgence**.

**Output:** `Narrative_Report` (DataFrame with Stage labels).

---

### Module B: The Mapper (LLM CoT)

**Goal:** 将叙事转化为精准股票池。

**Process:**
1. Receive `Target_Topic`.
2. **LLM Reasoning:** Apply CoT Prompt to identify logic chain.
3. **Search:** Query iWencai for stocks matching logic.
4. **Filter:** Market Cap 50-300亿, Non-ST.

**Output:** `Candidate_Pool`.

---

### Module C: The Quant (Microstructure)

**Goal:** 择时与买点确认。

**Logic:**
1. **Pre-market:** Check 9:25 Call Auction Volume.
   - If `Abnormal_High`, flag as `Priority_Buy`.
2. **Intraday:** Monitor for Ignition (1-min price rise > 3%).
3. **Pattern:** Check for Weak-to-Strong structure.
   - Yesterday: divergent/烂板
   - Today: consistent + 量能配合

**Output:** `Actionable_Signals` (Buy/Wait).

---

### Module D: The Trader (Smart Money Guard)

**Goal:** 风控与止盈。

**Logic:**
1. **Entry Sizing:**
   - S-Tier Narrative + Call Auction Confirmation = **40% Position**
   - A-Tier = 20% Position
   - B-Tier = 10% Position
2. **Exit Rule:**
   - Narrative Score Drop
   - OR Smart Money Divergence (Price up, Money out)

**Output:** `Execution Plan`.

---

## 5. Development Roadmap (Next Steps)

### Phase 1: Prompt Engineering (Module B)
- [ ] 在 Cursor 中测试 **"CoT 概念映射"** 的 Prompt
- [ ] 确保 LLM 能正确联想：新闻 → 核心技术 → 供应链 → A股标的

### Phase 2: Microstructure Algo (Module C)
- [ ] 编写计算 **"竞价抢筹系数"** 的 Python 脚本
- [ ] 需 L1/L2 数据支持，暂用分钟级数据模拟

### Phase 3: Backtest (SIRS-V)
- [ ] 手动复盘最近的一个主线 (如：商业航天)
- [ ] 记录其在 **"潜伏 → 爆发 → 休眠 → 二波"** 各阶段的特征
- [ ] 校准 SIRS-V 模型参数

---

## 6. Current File Structure

```
D:\Narrative_Hunter\
├── Narrative_Hunter_Master_Plan.md   # 本文件 - 系统总规划 v2.0
├── PROJECT_MANIFESTO.md              # 项目宣言 - 快速参考
├── main.py                           # 主程序入口
├── data_loader.py                    # Module A v2.0 - 多源数据采集 + 源权重
├── mapper.py                         # Module B - 标的映射 (语义匹配)
├── demo.py                           # MVP 演示脚本
└── requirements.txt                  # 依赖列表
```

---

## 7. API Credentials (Reference Only)

```python
TUSHARE_TOKEN = "5ad22032fe76d18a463766742275d07b399fe5b7988a2420891fa045"
DOUBAO_API_KEY = "96151b42-e4f2-4935-b3c9-8c06d7c142e1"
DOUBAO_BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"
DOUBAO_MODEL_ID = "ep-m-20260116162600-qkpxj"
```

---

## 8. Guidelines for Agent

1. **Read First:** Always read this file to understand the SIRS-V model and trading logic.
2. **No Hallucinations:** Do not invent stock tickers. Always verify with AkShare/iWencai.
3. **Local First:** Prioritize using the local GPU (4090D) for heavy lifting.
4. **SIRS-V Priority:** Focus on identifying **Resurgence** (二波) signals - highest ROI.
5. **Code Style:** Modular Python, Type Hints, robust Error Handling.

---

*"The second wave of a narrative is where fortunes are made. Find the dormant story before it reignites."*
