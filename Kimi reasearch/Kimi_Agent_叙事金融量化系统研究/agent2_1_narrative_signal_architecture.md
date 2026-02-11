# ANTS叙事信号系统架构设计文档

> **文档版本**: v1.0  
> **设计阶段**: 技术架构设计  
> **适用范围**: A股/H股叙事信号系统  
> **理论基础**: Shiller (2020) 叙事经济学 + Bybee et al. (2023) 叙事资产定价模型

---

## 目录

1. [系统架构总览](#1-系统架构总览)
2. [数据层设计](#2-数据层设计)
3. [LLM信号提取层](#3-llm信号提取层)
4. [信号验证层](#4-信号验证层)
5. [技术权衡分析](#5-技术权衡分析)
6. [A股特殊性处理方案](#6-股特殊性处理方案)
7. [技术选型清单](#7-技术选型清单)
8. [附录：核心Prompt模板库](#8-附录核心prompt模板库)

---

## 1. 系统架构总览

### 1.1 数据流架构图 (Mermaid)

```mermaid
flowchart TB
    subgraph 数据源层["📊 数据源层 (Data Sources)"]
        DS1[新闻源<br/>财联社/华尔街见闻/21财经]
        DS2[公告披露<br/>CNINFO/巨潮资讯]
        DS3[社交媒体<br/>雪球/富途牛牛/微博]
        DS4[政策文件<br/>国务院/央行/证监会]
        DS5[研究报告<br/>券商研报/机构观点]
        DS6[行情数据<br/>Tushare/AkShare]
    end

    subgraph 采集层["🔌 采集层 (Ingestion Layer)"]
        C1[WebSocket<br/>实时推送]
        C2[REST API<br/>定时拉取]
        C3[爬虫集群<br/>Scrapy/Crawlee]
        C4[PDF解析<br/>PyPDF2/pdfplumber]
        C5[消息队列<br/>Kafka]
    end

    subgraph 处理层["⚙️ 处理层 (Processing Layer)"]
        P1[文本清洗<br/>去重/噪声过滤]
        P2[实体识别<br/>NER/股票代码提取]
        P3[时间戳对齐<br/>事件时序标准化]
        P4[向量化存储<br/>Milvus/Pinecone]
        P5[流处理引擎<br/>Flink/Spark Streaming]
    end

    subgraph LLM层["🧠 LLM认知层 (Cognition Layer)"]
        L1[叙事提取Agent<br/>Narrative Extraction]
        L2[情感分析Agent<br/>Sentiment Analysis]
        L3[信号生成Agent<br/>Signal Generation]
        L4[假叙事检测Agent<br/>False Narrative Detection]
        L5[RAG检索增强<br/>向量检索+上下文]
    end

    subgraph 信号层["📈 信号层 (Signal Layer)"]
        S1[叙事主题标签<br/>Theme Classification]
        S2[情感极性评分<br/>-1~+1标准化]
        S3[叙事强度指数<br/>传播度×情感度]
        S4[交易信号生成<br/>BUY/SELL/HOLD]
        S5[置信度评分<br/>0~100%]
    end

    subgraph 验证层["✅ 验证层 (Validation Layer)"]
        V1[价格反馈验证<br/>24h/72h窗口]
        V2[交叉验证<br/>多源叙事一致性]
        V3[SIR模型拟合<br/>传播曲线分析]
        V4[假叙事标记<br/>操纵/谣言识别]
        V5[信号质量评分<br/>历史准确率回测]
    end

    subgraph 执行层["🚀 执行层 (Execution Layer)"]
        E1[QMT/Ptrade<br/>A股实盘]
        E2[富途/老虎<br/>H股通实盘]
        E3[模拟交易<br/>回测验证]
        E4[风控模块<br/>止损/仓位管理]
    end

    DS1 --> C1
    DS2 --> C2
    DS3 --> C3
    DS4 --> C4
    DS5 --> C4
    DS6 --> C2

    C1 --> C5
    C2 --> C5
    C3 --> C5
    C4 --> C5

    C5 --> P1
    P1 --> P2
    P2 --> P3
    P3 --> P4
    P3 --> P5

    P5 --> L1
    P4 --> L5
    L5 --> L1
    L1 --> L2
    L2 --> L3
    L3 --> L4

    L3 --> S1
    L3 --> S2
    L3 --> S3
    L3 --> S4
    L3 --> S5

    S4 --> V1
    S4 --> V2
    V1 --> V3
    V2 --> V3
    V3 --> V4
    V4 --> V5

    V5 --> E1
    V5 --> E2
    V5 --> E3
    E3 --> E4
    E1 --> E4
    E2 --> E4
```

### 1.2 分层架构说明

| 层级 | 核心职责 | 关键技术 | 延迟要求 |
|------|----------|----------|----------|
| **数据源层** | 多源异构数据采集 | Tushare/AkShare/CNINFO API | - |
| **采集层** | 实时数据接入 | Kafka + WebSocket | <100ms |
| **处理层** | 清洗/标准化/向量化 | Flink + Milvus | <500ms |
| **LLM层** | 叙事理解与信号生成 | DeepSeek-R1/GPT-4o | 2-10s |
| **信号层** | 结构化信号输出 | Python Pipelines | <100ms |
| **验证层** | 信号质量验证 | SIR模型 + 回测引擎 | 异步 |
| **执行层** | 交易执行 | QMT/Ptrade API | <1s |

---

## 2. 数据层设计

### 2.1 多源异构数据融合架构

#### 2.1.1 数据源分类与特性

| 数据源类型 | 代表平台 | 更新频率 | 数据格式 | 质量等级 | 延迟敏感度 |
|------------|----------|----------|----------|----------|------------|
| **官方公告** | CNINFO/巨潮 | 实时 | PDF/HTML | ★★★★★ | 高 |
| **财经新闻** | 财联社/华尔街 | 分钟级 | JSON/HTML | ★★★★☆ | 高 |
| **社交媒体** | 雪球/富途 | 秒级 | JSON/API | ★★★☆☆ | 中 |
| **政策文件** | 国务院/央行 | 日/周级 | PDF/Word | ★★★★★ | 中 |
| **研究报告** | 券商研报 | 日级 | PDF | ★★★★☆ | 低 |
| **行情数据** | Tushare | 分钟级 | API | ★★★★★ | 极高 |

#### 2.1.2 数据融合统一Schema

```json
{
  "event_id": "uuid_v7",
  "timestamp": "2025-01-15T09:30:00+08:00",
  "source": {
    "type": "news|announcement|social|policy|research|market",
    "platform": "财联社",
    "url": "https://...",
    "reliability_score": 0.85
  },
  "content": {
    "raw_text": "原始文本内容",
    "cleaned_text": "清洗后文本",
    "language": "zh-CN",
    "length": 256
  },
  "entities": {
    "stocks": [{"code": "000001.SZ", "name": "平安银行", "mention_count": 3}],
    "sectors": [{"name": "银行", "sentiment": 0.6}],
    "concepts": [{"name": "数字人民币", "relevance": 0.9}]
  },
  "narrative": {
    "theme": "政策利好",
    "sub_theme": "央行降准",
    "keywords": ["降准", "流动性", "宽松"],
    "sentiment": 0.72,
    "intensity": 0.85,
    "novelty": 0.65
  },
  "signal": {
    "direction": "BUY",
    "confidence": 0.78,
    "time_horizon": "1-5d",
    "target_sectors": ["银行", "地产"],
    "risk_level": "medium"
  },
  "validation": {
    "price_reaction_24h": 0.03,
    "is_false_narrative": false,
    "historical_accuracy": 0.72
  }
}
```

### 2.2 实时流处理架构

#### 2.2.1 流处理拓扑

```mermaid
flowchart LR
    A[Raw Stream] --> B{Source Router}
    B -->|High Priority| C[Fast Lane<br/>Kafka Priority Topic]
    B -->|Normal| D[Normal Lane<br/>Standard Topic]
    B -->|Batch| E[Slow Lane<br/>Batch Queue]

    C --> F[Stream Processor<br/>Flink]
    D --> F
    E --> G[Batch Processor<br/>Spark]

    F --> H[Feature Store<br/>Redis]
    G --> I[Data Lake<br/>Parquet/S3]

    H --> J[LLM Inference<br/>API Call]
    I --> K[Offline Training<br/>Model Update]
```

#### 2.2.2 高并发处理策略

**分片策略（Sharding）**:
- 按股票代码哈希分片：确保同一股票的所有事件进入同一分区
- 按时间窗口分片：5分钟滚动窗口聚合
- 按叙事主题分片：热门主题单独通道

**背压处理（Backpressure）**:
```python
# 伪代码示例
class BackpressureHandler:
    def __init__(self):
        self.queue_depth_threshold = 10000
        self.sampling_rate = 1.0

    def handle_overflow(self, queue_depth):
        if queue_depth > self.queue_depth_threshold:
            # 启用采样降级
            self.sampling_rate = max(0.1, self.queue_depth_threshold / queue_depth)
            # 优先处理高置信度事件
            self.enable_priority_filtering()
        else:
            self.sampling_rate = 1.0
```

### 2.3 数据质量与清洗

#### 2.3.1 噪声过滤规则

| 噪声类型 | 检测方法 | 处理策略 |
|----------|----------|----------|
| **重复内容** | SimHash/MinHash | 去重，保留最早版本 |
| **广告软文** | 关键词+URL特征 | 丢弃或降级 |
| **机器生成** | 困惑度检测 | 人工审核队列 |
| **情绪化极端** | 情感极性绝对值>0.95 | 标记为噪声 |
| **无关内容** | 股票实体缺失 | 过滤 |

#### 2.3.2 时效性保证机制

```python
class TimelinessManager:
    """
    时效性分级处理
    """
    SLA_CONFIG = {
        'breaking_news': {'max_delay_ms': 5000, 'priority': 1},
        'announcement': {'max_delay_ms': 30000, 'priority': 2},
        'social_media': {'max_delay_ms': 60000, 'priority': 3},
        'research_report': {'max_delay_ms': 300000, 'priority': 4}
    }

    def process_with_sla(self, event):
        sla = self.SLA_CONFIG.get(event.source_type)
        if event.age_ms > sla['max_delay_ms']:
            # 降级处理：跳过LLM，使用规则引擎
            return self.fallback_processing(event)
        return self.full_processing(event)
```

---

## 3. LLM信号提取层

### 3.1 Prompt工程设计框架

#### 3.1.1 标准化Prompt结构

所有Prompt遵循以下结构：

```
【角色定义】
【任务描述】
【输入格式】
【输出格式】
【Few-shot示例】
【约束条件】
【待处理内容】
```

#### 3.1.2 动态Prompt组装

```python
class PromptAssembler:
    def __init__(self):
        self.templates = self.load_templates()
        self.few_shot_db = FewShotDatabase()

    def assemble(self, task_type, context, examples_count=3):
        """
        动态组装Prompt
        """
        base_prompt = self.templates[task_type]

        # 检索相关Few-shot示例
        similar_examples = self.few_shot_db.retrieve(
            query=context,
            k=examples_count
        )

        # 组装完整Prompt
        full_prompt = f"""
{base_prompt['role']}

{base_prompt['task']}

【相关背景】
{context}

【参考示例】
{self.format_examples(similar_examples)}

【输出要求】
{base_prompt['output_format']}

【待分析内容】
{context['raw_text']}
"""
        return full_prompt
```

### 3.2 Few-shot示例库构建

#### 3.2.1 A股特色标注样本设计

**样本分类体系**:

```yaml
narrative_categories:
  policy:
    - 货币政策: [降准, 降息, MLF, LPR]
    - 财政政策: [专项债, 基建投资, 减税降费]
    - 产业政策: [新能源补贴, 芯片扶持, 房地产调控]
    - 监管政策: [IPO放缓, 减持新规, 退市制度]

  market_sentiment:
    - 牛市叙事: [牛市来了, 万点不是梦, 历史性机会]
    - 熊市叙事: [熊市不言底, 割肉离场, 系统性风险]
    - 板块轮动: [风格切换, 高低切换, 抱团瓦解]

  company_specific:
    - 业绩超预期: [净利润大增, 营收创新高, 毛利率提升]
    - 并购重组: [借壳上市, 资产注入, 控制权变更]
    - 技术突破: [国产替代, 技术领先, 专利获批]
```

#### 3.2.2 Few-shot示例格式

```json
{
  "example_id": "fs_001",
  "category": "policy/monetary",
  "input": "央行决定于2024年2月5日下调金融机构存款准备金率0.5个百分点，向市场提供长期流动性约1万亿元。",
  "output": {
    "narrative_theme": "货币政策宽松",
    "sub_theme": "全面降准",
    "sentiment": 0.75,
    "intensity": 0.85,
    "affected_sectors": ["银行", "地产", "券商"],
    "time_horizon": "短期(1-5日)",
    "confidence": 0.90,
    "key_signals": ["降准0.5%", "1万亿流动性"]
  },
  "validation": {
    "actual_market_reaction": 0.023,
    "prediction_accuracy": true
  }
}
```

### 3.3 推理链（Chain-of-Thought）设计

#### 3.3.1 CoT流程图

```mermaid
flowchart TD
    A[原始文本输入] --> B[Step1: 实体识别]
    B --> C[Step2: 主题分类]
    C --> D[Step3: 情感分析]
    D --> E[Step4: 强度评估]
    E --> F[Step5: 信号生成]
    F --> G[Step6: 置信度校准]

    B --> B1[识别提及股票]
    B --> B2[识别行业板块]
    B --> B3[识别关键概念]

    C --> C1[匹配叙事模板]
    C --> C2[判断叙事类型]
    C --> C3[评估新颖程度]

    D --> D1[判断情感极性]
    D --> D2[量化情感强度]
    D --> D3[识别情感对象]

    E --> E1[传播范围评估]
    E --> E2[信息源可信度]
    E --> E3[历史相似度]

    F --> F1[方向判断]
    F --> F2[时间窗口]
    F --> F3[目标标的]

    G --> G1[历史回测验证]
    G --> G2[多源交叉验证]
    G --> G3[输出置信度]
```

---

## 4. 信号验证层

### 4.1 价格反应验证反馈回路

#### 4.1.1 验证窗口设计

| 验证窗口 | 用途 | 触发条件 |
|----------|------|----------|
| **即时验证(1h)** | 流动性验证 | 高置信度信号 |
| **日度验证(24h)** | 短期趋势验证 | 所有交易信号 |
| **周度验证(5d)** | 中期效果评估 | 策略优化 |
| **月度验证(20d)** | 策略迭代 | 模型重训练 |

#### 4.1.2 反馈回路架构

```mermaid
flowchart LR
    A[信号生成] --> B[交易执行]
    B --> C[价格追踪]
    C --> D{验证窗口}
    D -->|1h| E[即时反馈]
    D -->|24h| F[日度反馈]
    D -->|5d| G[周度反馈]
    D -->|20d| H[月度反馈]

    E --> I[信号质量评分]
    F --> I
    G --> I
    H --> I

    I --> J[模型微调]
    I --> K[Prompt优化]
    I --> L[阈值调整]

    J --> A
    K --> A
    L --> A
```

### 4.2 假叙事(False Narrative)检测机制

#### 4.2.1 假叙事类型与检测方法

| 假叙事类型 | 特征 | 检测方法 | 置信度阈值 |
|------------|------|----------|------------|
| **市场操纵** | 配合拉抬/打压 | 价格-文本时间关联 | >0.8 |
| **谣言传播** | 无权威来源 | 信息源可信度评分 | <0.3 |
| **过度解读** | 偏离原意 | 原文-解读相似度 | <0.5 |
| **旧闻翻炒** | 时间错位 | 发布时间检测 | 标记 |
| **AI生成** | 机器特征 | 困惑度+统计检测 | >0.7 |

#### 4.2.2 假叙事检测Pipeline

```python
class FalseNarrativeDetector:
    def __init__(self):
        self.source_credibility = SourceCredibilityDB()
        self.price_analyzer = PricePatternAnalyzer()
        self.text_analyzer = TextAuthenticityAnalyzer()

    def detect(self, narrative_event):
        scores = {
            'source_credibility': self.check_source(narrative_event),
            'price_correlation': self.check_price_pattern(narrative_event),
            'text_authenticity': self.check_text_authenticity(narrative_event),
            'temporal_consistency': self.check_temporal(narrative_event),
            'cross_source_validation': self.cross_validate(narrative_event)
        }

        # 综合评分
        false_probability = self.ensemble_score(scores)

        return {
            'is_false_narrative': false_probability > 0.7,
            'false_probability': false_probability,
            'risk_factors': self.identify_risk_factors(scores),
            'recommended_action': self.recommend_action(false_probability)
        }

    def check_price_pattern(self, event):
        """
        检测价格操纵模式
        """
        # 获取事件前后价格数据
        price_data = self.get_price_window(
            event['stocks'], 
            event['timestamp'],
            window_hours=48
        )

        # 检测异常模式
        patterns = {
            'pump_before_news': self.detect_pump_pattern(price_data),
            'dump_after_news': self.detect_dump_pattern(price_data),
            'volume_spike': self.detect_volume_anomaly(price_data),
            'coordination_signal': self.detect_coordination(price_data)
        }

        return patterns
```

#### 4.2.3 SIR模型传播验证

```python
class SIRValidator:
    """
    基于修正SIR模型的叙事传播验证
    """
    def __init__(self):
        self.beta = 0.8  # 传播率
        self.gamma = 0.3  # 恢复率
        self.delta = 0.1  # 遗忘率

    def fit_sir_model(self, narrative_data):
        """
        拟合SIR模型到实际传播数据
        """
        # 提取传播数据
        t = narrative_data['time_series']
        I = narrative_data['infected_count']  # 传播中
        R = narrative_data['recovered_count']  # 已恢复/遗忘

        # 参数拟合
        from scipy.optimize import curve_fit

        def sir_model(t, beta, gamma, delta):
            # 修正SIR模型微分方程
            dSdt = -beta * S * I / N + delta * R
            dIdt = beta * S * I / N - gamma * I
            dRdt = gamma * I - delta * R
            return dIdt

        params, _ = curve_fit(sir_model, t, I)

        # 计算拟合优度
        fitted_I = sir_model(t, *params)
        r_squared = self.calculate_r_squared(I, fitted_I)

        # 预测峰值和反转
        peak_prediction = self.predict_peak(params, t[-1])

        return {
            'fitted_params': params,
            'r_squared': r_squared,
            'peak_prediction': peak_prediction,
            'is_natural_spread': r_squared > 0.7,
            'reversal_probability': self.calculate_reversal_prob(params)
        }
```

---

## 5. 技术权衡分析

### 5.1 不同技术路径延迟对比

| 技术路径 | 端到端延迟 | 准确率 | 成本 | 适用场景 |
|----------|------------|--------|------|----------|
| **规则引擎** | <50ms | 60% | 低 | 高频过滤 |
| **轻量模型(BERT-base)** | 200-500ms | 75% | 中 | 中频信号 |
| **大模型API(GPT-4o)** | 2-5s | 85% | 高 | 低频高质量 |
| **大模型本地(DeepSeek)** | 1-3s | 82% | 中高 | 平衡方案 |
| **多模型集成** | 3-8s | 88% | 很高 | 关键决策 |

### 5.2 准确率与延迟权衡矩阵

```
                    延迟要求
              低(<1s)    中(1-5s)    高(>5s)
            ┌─────────┬─────────┬─────────┐
      高(>85%)│ 规则+轻量│ 大模型API│ 多模型  │
准确率      │  模型    │         │  集成   │
            ├─────────┼─────────┼─────────┤
      中(75-85%)│ 规则引擎 │ 本地大模型│ 增强RAG │
            │         │         │         │
            ├─────────┼─────────┼─────────┤
      低(<75%) │ 关键词   │ 简单分类 │ 基线模型│
            │  匹配    │  模型    │         │
            └─────────┴─────────┴─────────┘
```

### 5.3 推荐配置

#### 5.3.1 高频率场景（日内交易）

```yaml
high_frequency_config:
  latency_target: "<500ms"
  accuracy_target: ">70%"

  pipeline:
    - layer: "filter"
      method: "rule_based"
      latency_budget: "50ms"
    - layer: "classification"
      method: "finbert_light"
      latency_budget: "200ms"
    - layer: "scoring"
      method: "heuristic"
      latency_budget: "100ms"

  llm_usage: "fallback_only"
  batch_size: 32
  hardware: "GPU_T4"
```

#### 5.3.2 中频率场景（1-5日持仓）

```yaml
medium_frequency_config:
  latency_target: "<5s"
  accuracy_target: ">80%"

  pipeline:
    - layer: "preprocessing"
      method: "standard"
      latency_budget: "500ms"
    - layer: "narrative_extraction"
      method: "deepseek_r1_local"
      latency_budget: "3000ms"
    - layer: "validation"
      method: "rag_enhanced"
      latency_budget: "1000ms"

  llm_usage: "primary"
  batch_size: 8
  hardware: "GPU_A100_40G"
```

#### 5.3.3 低频率场景（周度/月度）

```yaml
low_frequency_config:
  latency_target: "<60s"
  accuracy_target: ">85%"

  pipeline:
    - layer: "comprehensive_analysis"
      method: "multi_agent"
      latency_budget: "30000ms"
    - layer: "cross_validation"
      method: "ensemble_llm"
      latency_budget: "20000ms"
    - layer: "deep_reasoning"
      method: "gpt4o_api"
      latency_budget: "10000ms"

  llm_usage: "ensemble"
  batch_size: 1
  hardware: "GPU_A100_80G_x2"
```

---

## 6. A股特殊性处理方案

### 6.1 政策文件特殊解析策略

#### 6.1.1 政策文件分层解析

```python
class PolicyDocumentParser:
    """
    A股政策文件特殊解析器
    """
    POLICY_HIERARCHY = {
        '顶级': ['中共中央', '国务院', '中央政治局'],
        '部委级': ['央行', '证监会', '银保监会', '发改委'],
        '地方级': ['省政府', '市政府', '自贸区'],
        '自律级': ['交易所', '行业协会', '自律组织']
    }

    KEYWORD_IMPACT = {
        '大力支持': 0.9,
        '积极推进': 0.7,
        '稳妥推进': 0.5,
        '规范发展': 0.3,
        '防范风险': -0.3,
        '严格监管': -0.5,
        '严禁': -0.8,
        '严厉打击': -0.9
    }

    def parse(self, document):
        # 1. 识别发文机关层级
        authority_level = self.identify_authority(document['issuer'])

        # 2. 提取关键政策表述
        key_expressions = self.extract_policy_expressions(document['content'])

        # 3. 识别受益/受损板块
        affected_sectors = self.identify_sector_impact(
            document['content'],
            key_expressions
        )

        # 4. 评估政策力度
        policy_strength = self.calculate_policy_strength(
            authority_level,
            key_expressions
        )

        # 5. 预测市场反应
        market_impact = self.predict_market_impact(
            policy_strength,
            affected_sectors
        )

        return {
            'authority_level': authority_level,
            'policy_strength': policy_strength,
            'affected_sectors': affected_sectors,
            'market_impact_prediction': market_impact,
            'implementation_timeline': self.extract_timeline(document),
            'historical_precedents': self.find_similar_policies(document)
        }
```

#### 6.1.2 政策影响评估矩阵

| 政策类型 | 典型关键词 | 即时反应 | 持续期 | 板块影响 |
|----------|------------|----------|--------|----------|
| **货币政策** | 降准/降息/MLF | 强烈 | 1-3日 | 银行、地产、券商 |
| **产业政策** | 补贴/扶持/规划 | 中等 | 1-4周 | 特定行业龙头 |
| **监管政策** | 规范/整顿/严禁 | 负面 | 1-8周 | 全行业/细分 |
| **资本市场** | IPO/减持/退市 | 强烈 | 1-5日 | 小盘/壳资源 |

### 6.2 中文隐喻/成语理解增强

#### 6.2.1 金融隐喻词典

```python
FINANCIAL_METAPHORS = {
    # 牛市隐喻
    '牛市相关': {
        '春暖花开': {'sentiment': 0.8, 'context': '市场回暖'},
        '扬帆起航': {'sentiment': 0.7, 'context': '上涨启动'},
        '芝麻开花节节高': {'sentiment': 0.9, 'context': '持续上涨'},
        '乘风破浪': {'sentiment': 0.8, 'context': '突破上涨'},
    },

    # 熊市隐喻
    '熊市相关': {
        '寒冬腊月': {'sentiment': -0.8, 'context': '市场低迷'},
        '一落千丈': {'sentiment': -0.9, 'context': '快速下跌'},
        '雪上加霜': {'sentiment': -0.8, 'context': '利空叠加'},
        '风雨飘摇': {'sentiment': -0.7, 'context': '市场不稳'},
    },

    # 政策隐喻
    '政策相关': {
        '定海神针': {'sentiment': 0.7, 'context': '政策托底'},
        '及时雨': {'sentiment': 0.8, 'context': '利好政策'},
        '紧箍咒': {'sentiment': -0.6, 'context': '监管收紧'},
        '开绿灯': {'sentiment': 0.7, 'context': '政策支持'},
    },

    # 个股隐喻
    '个股相关': {
        '黑马': {'sentiment': 0.7, 'context': '超预期上涨'},
        '白马': {'sentiment': 0.5, 'context': '稳健蓝筹'},
        '爆雷': {'sentiment': -0.9, 'context': '重大利空'},
        '踩雷': {'sentiment': -0.8, 'context': '投资失误'},
    }
}
```

#### 6.2.2 隐喻识别增强Prompt

```python
METAPHOR_ENHANCEMENT_PROMPT = """
【角色】
你是中文金融文本分析专家，擅长识别金融语境中的隐喻、成语和特殊表达。

【任务】
分析以下文本中的隐喻表达，并给出准确的金融含义解读。

【隐喻识别规则】
1. 识别文本中的成语、俗语、隐喻表达
2. 判断其在金融语境下的特殊含义
3. 评估其对情感分析的影响

【输出格式】
{
  "metaphors": [
    {
      "expression": "原文表达",
      "literal_meaning": "字面意思",
      "financial_meaning": "金融语境含义",
      "sentiment_adjustment": 情感调整值,
      "confidence": 识别置信度
    }
  ],
  "adjusted_sentiment": 调整后的情感得分,
  "reasoning": "调整理由"
}
"""
```

### 6.3 社交媒体噪声过滤

#### 6.3.1 雪球/富途/微博特殊处理

```python
class SocialMediaFilter:
    """
    A股社交媒体噪声过滤器
    """

    # 雪球特殊规则
    XUEQIU_RULES = {
        'noise_patterns': [
            r'\$[\w]+\$',  # 股票代码重复
            r'【.*?】',     # 无意义标签
            r'转发.*',      # 纯转发
        ],
        'quality_signals': [
            '粉丝数>1000',
            '历史预测准确率>0.6',
            '原创内容比例>0.7',
            '平均互动率>0.05'
        ]
    }

    # 微博特殊规则
    WEIBO_RULES = {
        'noise_patterns': [
            r'#.*?#',       # 话题标签
            r'@\w+',        # @用户
            r'http[s]?://', # 外链
        ],
        'quality_signals': [
            '认证用户',
            '财经领域认证',
            '历史发言一致性>0.7',
            '无营销号特征'
        ]
    }

    # 富途牛牛特殊规则
    FUTU_RULES = {
        'noise_patterns': [
            r'\[图片\]',
            r'\[表情\]',
            r'跟单.*',
        ],
        'quality_signals': [
            '持仓验证',
            '交易记录验证',
            '社区等级>LV5'
        ]
    }

    def filter(self, post, platform):
        rules = getattr(self, f'{platform.upper()}_RULES')

        # 1. 噪声检测
        noise_score = self.calculate_noise_score(post, rules['noise_patterns'])

        # 2. 质量评分
        quality_score = self.calculate_quality_score(post, rules['quality_signals'])

        # 3. 综合判断
        if noise_score > 0.7 or quality_score < 0.3:
            return {'is_valid': False, 'reason': 'low_quality'}

        # 4. 内容清洗
        cleaned_content = self.clean_content(post['content'], rules['noise_patterns'])

        return {
            'is_valid': True,
            'cleaned_content': cleaned_content,
            'quality_score': quality_score,
            'credibility_boost': self.get_credibility_boost(quality_score)
        }
```

### 6.4 H股特殊性分析

#### 6.4.1 A→H股叙事传导机制

```python
class AHTransmissionAnalyzer:
    """
    A股到H股叙事传导分析器
    """

    # 传导时滞统计（基于历史数据）
    TRANSMISSION_LAG = {
        '政策叙事': {'mean': 1.2, 'std': 0.5, 'max': 3},
        '业绩叙事': {'mean': 0.8, 'std': 0.3, 'max': 2},
        '行业叙事': {'mean': 1.5, 'std': 0.7, 'max': 4},
        '概念叙事': {'mean': 2.1, 'std': 1.0, 'max': 5},
    }

    # 南向资金影响系数
    SOUTH_BOUND_FACTOR = {
        '高流入日': 1.5,  # 传导加速
        '正常日': 1.0,
        '低流入日': 0.7,  # 传导延缓
    }

    def analyze_transmission(self, narrative_event):
        """
        分析叙事从A股到H股的传导
        """
        # 1. 确定叙事类型
        narrative_type = narrative_event['narrative_type']

        # 2. 获取基础传导时滞
        base_lag = self.TRANSMISSION_LAG[narrative_type]

        # 3. 获取南向资金状态
        south_bound_flow = self.get_south_bound_flow()
        flow_factor = self.SOUTH_BOUND_FACTOR[south_bound_flow]

        # 4. 计算调整后的传导时滞
        adjusted_lag = {
            'expected_hours': base_lag['mean'] * flow_factor * 24,
            'confidence_interval': [
                base_lag['mean'] - base_lag['std'],
                min(base_lag['mean'] + base_lag['std'], base_lag['max'])
            ]
        }

        # 5. 识别传导标的
        ah_pairs = self.get_ah_pairs(narrative_event['affected_stocks'])

        # 6. 预测H股反应
        h_prediction = self.predict_h_reaction(
            narrative_event,
            ah_pairs,
            adjusted_lag
        )

        return {
            'transmission_lag': adjusted_lag,
            'ah_pairs': ah_pairs,
            'h_prediction': h_prediction,
            'arbitrage_opportunity': self.calculate_arbitrage(ah_pairs, adjusted_lag)
        }
```

#### 6.4.2 H股特殊风险因子

| 风险因子 | 描述 | 影响程度 | 检测方法 |
|----------|------|----------|----------|
| **汇率风险** | 港币/人民币汇率波动 | 中等 | 实时汇率监控 |
| **外资流向** | 北向资金/国际资本 | 高 | 资金流向数据 |
| **ADR联动** | 美股中概股影响 | 中高 | 夜盘价格监控 |
| **港股通限制** | 买入额度/标的限制 | 中 | 额度实时监控 |
| **做空机制** | 港股可做空 | 高 | 沽空比例监控 |

---

## 7. 技术选型清单

### 7.1 开源组件推荐

| 功能模块 | 推荐方案 | 备选方案 | 选择理由 |
|----------|----------|----------|----------|
| **消息队列** | Apache Kafka | RabbitMQ, Pulsar | 高吞吐、生态成熟 |
| **流处理** | Apache Flink | Spark Streaming, Kafka Streams | 低延迟、精确一次 |
| **向量数据库** | Milvus | Pinecone, Weaviate | 开源、性能好 |
| **缓存** | Redis | Memcached | 数据结构丰富 |
| **时序数据库** | TimescaleDB | InfluxDB, ClickHouse | SQL兼容、金融友好 |
| **任务调度** | Apache Airflow | Prefect, Dagster | 可视化、依赖管理 |
| **监控** | Prometheus+Grafana | Datadog | 开源、云原生 |
| **LLM推理** | vLLM | TGI, TensorRT-LLM | 高吞吐、PagedAttention |

### 7.2 API服务推荐

| 服务类型 | 推荐方案 | 费用估算 | 适用场景 |
|----------|----------|----------|----------|
| **LLM API** | DeepSeek API | ¥0.002/1K tokens | 主力推理 |
| **LLM API** | GPT-4o API | $0.005/1K tokens | 高质量需求 |
| **数据API** | Tushare Pro | ¥500-5000/月 | A股数据 |
| **数据API** | AkShare | 免费 | 补充数据源 |
| **公告API** | CNINFO | 按量计费 | 官方公告 |
| **舆情API** |  Wind/同花顺 | 企业询价 | 社交媒体 |
| **Embedding** |  OpenAI/BGE | 按需 | 向量化 |

### 7.3 硬件需求估算

#### 7.3.1 开发环境

```yaml
dev_environment:
  minimum:
    cpu: "8核"
    memory: "32GB"
    storage: "500GB SSD"
    gpu: "RTX 4090 24GB"

  recommended:
    cpu: "16核"
    memory: "64GB"
    storage: "1TB NVMe SSD"
    gpu: "RTX 4090 24GB x2"
```

#### 7.3.2 生产环境

```yaml
production_environment:
  # 流处理集群
  streaming_cluster:
    nodes: 3
    per_node:
      cpu: "32核"
      memory: "128GB"
      storage: "2TB NVMe SSD"

  # LLM推理集群
  inference_cluster:
    nodes: 2
    per_node:
      cpu: "64核"
      memory: "512GB"
      gpu: "A100 80GB x4"

  # 数据存储
  storage:
    hot_storage: "10TB SSD"
    warm_storage: "50TB HDD"
    cold_storage: "200TB Object Storage"

  # 预估月成本（云环境）
  estimated_monthly_cost:
    aliyun: "¥30,000-50,000"
    aws: "$4,000-7,000"
```

---

## 8. 附录：核心Prompt模板库

### 8.1 叙事提取Prompt

#### 中文版本

```
【角色定义】
你是一位专业的A股金融叙事分析师，擅长从财经文本中提取核心投资叙事。

【任务描述】
分析以下财经文本，提取其中的核心投资叙事，包括：
1. 叙事主题（政策/业绩/行业/概念/宏观）
2. 叙事子主题（具体细分）
3. 涉及的股票代码和板块
4. 叙事情感倾向（看涨/看跌/中性）
5. 叙事强度（传播范围×信息重要性）
6. 预期影响时间窗口

【输出格式】
请以JSON格式输出：
{
  "narrative_theme": "叙事主题",
  "sub_theme": "子主题",
  "sentiment": "bullish|bearish|neutral",
  "sentiment_score": 0.75,
  "intensity_score": 0.85,
  "affected_stocks": ["000001.SZ", "600000.SH"],
  "affected_sectors": ["银行", "地产"],
  "time_horizon": "1-5d|1-4w|1-3m",
  "key_points": ["要点1", "要点2"],
  "confidence": 0.80
}

【约束条件】
- sentiment_score范围: -1.0到+1.0
- intensity_score范围: 0.0到1.0
- confidence范围: 0.0到1.0
- 股票代码必须使用标准格式（6位代码.交易所）
- 如无法识别股票代码，affected_stocks留空数组

【待分析文本】
{text}
```

#### English Version

```
【Role Definition】
You are a professional A-share financial narrative analyst, skilled at extracting core investment narratives from financial texts.

【Task Description】
Analyze the following financial text and extract its core investment narrative, including:
1. Narrative theme (Policy/Earnings/Industry/Concept/Macro)
2. Narrative sub-theme (specific category)
3. Involved stock codes and sectors
4. Narrative sentiment (bullish/bearish/neutral)
5. Narrative intensity (spread scope x information importance)
6. Expected impact time window

【Output Format】
Please output in JSON format:
{
  "narrative_theme": "theme name",
  "sub_theme": "sub-theme name",
  "sentiment": "bullish|bearish|neutral",
  "sentiment_score": 0.75,
  "intensity_score": 0.85,
  "affected_stocks": ["000001.SZ", "600000.SH"],
  "affected_sectors": ["Banking", "Real Estate"],
  "time_horizon": "1-5d|1-4w|1-3m",
  "key_points": ["point 1", "point 2"],
  "confidence": 0.80
}

【Constraints】
- sentiment_score range: -1.0 to +1.0
- intensity_score range: 0.0 to 1.0
- confidence range: 0.0 to 1.0
- Stock codes must use standard format (6-digit.EXCHANGE)
- If stock codes cannot be identified, leave affected_stocks as empty array

【Text to Analyze】
{text}
```

### 8.2 情感分析Prompt

```
【角色定义】
你是中文金融情感分析专家，专注于A股市场的情感极性判断。

【任务描述】
对以下金融文本进行情感分析，判断其对相关股票/板块的情感倾向。

【分析维度】
1. 整体情感极性（看涨/看跌/中性）
2. 情感强度（0-1）
3. 情感对象（具体股票/板块）
4. 情感原因（触发因素）
5. 情感可信度（0-1）

【特殊说明】
- 注意识别中文金融隐喻和成语（如"春暖花开"=看涨，"寒冬腊月"=看跌）
- 区分事实陈述与观点表达
- 识别反讽和讽刺表达
- 考虑政策文本的特殊性（中性表述可能隐含重要信号）

【输出格式】
{
  "overall_sentiment": "bullish|bearish|neutral",
  "sentiment_score": 0.72,
  "intensity": 0.85,
  "targets": [
    {
      "type": "stock|sector|market",
      "name": "标的名称",
      "sentiment": "bullish|bearish|neutral",
      "score": 0.75,
      "reason": "情感原因"
    }
  ],
  "key_phrases": ["关键短语1", "关键短语2"],
  "credibility": 0.80,
  "uncertainty_factors": ["不确定因素1"]
}

【待分析文本】
{text}
```

### 8.3 信号生成Prompt

```
【角色定义】
你是A股量化交易信号生成专家，基于叙事分析结果生成可执行的交易信号。

【任务描述】
基于以下叙事分析结果，生成标准化的交易信号。

【输入数据】
- 叙事主题: {narrative_theme}
- 情感得分: {sentiment_score}
- 强度得分: {intensity_score}
- 涉及标的: {affected_stocks}
- 时间窗口: {time_horizon}
- 置信度: {confidence}
- 当前市场环境: {market_context}

【信号生成规则】
1. 信号方向:
   - sentiment_score > 0.6 + intensity > 0.7 → BUY
   - sentiment_score < -0.6 + intensity > 0.7 → SELL
   - 其他情况 → HOLD/WATCH

2. 仓位建议:
   - confidence > 0.8 + intensity > 0.8 → 重仓(20%)
   - confidence > 0.7 + intensity > 0.7 → 中仓(10%)
   - confidence > 0.6 + intensity > 0.6 → 轻仓(5%)
   - 其他 → 观望

3. 时间窗口:
   - 政策叙事 → 1-3日
   - 业绩叙事 → 1-5日
   - 行业叙事 → 1-4周
   - 概念叙事 → 1-2周

4. 止损设置:
   - 高风险信号 → -3%
   - 中风险信号 → -5%
   - 低风险信号 → -8%

【A股特殊约束】
- T+1交易制度：今日买入明日才能卖出
- 涨跌停限制：主板±10%，创业板/科创板±20%
- 考虑次日开盘跳空风险

【输出格式】
{
  "signal_id": "sig_{uuid}",
  "direction": "BUY|SELL|HOLD",
  "confidence": 0.78,
  "urgency": "immediate|high|medium|low",
  "targets": [
    {
      "code": "000001.SZ",
      "name": "平安银行",
      "position_pct": 0.10,
      "entry_strategy": "开盘价|限价单",
      "stop_loss": -0.05,
      "take_profit": 0.10,
      "time_horizon": "1-5d"
    }
  ],
  "risk_level": "high|medium|low",
  "max_position": 0.20,
  "reasoning": "信号生成逻辑说明",
  "caveats": ["风险提示1", "风险提示2"]
}

【市场环境】
{market_context}
```

### 8.4 假叙事检测Prompt

```
【角色定义】
你是金融虚假信息检测专家，专门识别A股市场的假叙事、谣言和市场操纵信号。

【任务描述】
对以下叙事进行真实性验证，识别可能的假叙事特征。

【检测维度】
1. 信息源可信度
2. 内容真实性指标
3. 传播模式异常
4. 价格操纵痕迹
5. 历史相似案例

【假叙事特征库】
- 市场操纵特征:
  * 消息发布前价格异常上涨/下跌
  * 成交量突然放大后消息发布
  * 多个小号同时发布相似内容
  * 配合大宗交易或龙虎榜异动

- 谣言特征:
  * 无权威来源或来源模糊
  * 使用"据传""听说""内部消息"等措辞
  * 内容过于具体但无法验证
  * 情绪化煽动性语言

- AI生成特征:
  * 文本流畅但缺乏深度
  * 观点过于"正确"和"平衡"
  * 缺乏具体数据和案例支撑
  * 语言模式统计异常

【验证流程】
Step 1: 信息源验证 → 检查发布者身份、历史记录
Step 2: 内容验证 → 与官方渠道交叉验证
Step 3: 时间验证 → 检查是否为旧闻翻炒
Step 4: 传播验证 → 分析传播路径和速度
Step 5: 价格验证 → 检查价格-消息时间关联

【输出格式】
{
  "is_false_narrative": false,
  "false_probability": 0.25,
  "risk_level": "low|medium|high|critical",
  "detection_dimensions": {
    "source_credibility": {
      "score": 0.85,
      "assessment": "信息源可信",
      "details": "官方媒体发布，有明确作者"
    },
    "content_authenticity": {
      "score": 0.80,
      "assessment": "内容基本可信",
      "details": "可与公开信息交叉验证"
    },
    "propagation_pattern": {
      "score": 0.90,
      "assessment": "传播模式正常",
      "details": "自然传播，无异常加速"
    },
    "price_correlation": {
      "score": 0.75,
      "assessment": "价格反应合理",
      "details": "无明显的消息前异动"
    }
  },
  "warning_signs": ["警告信号1"],
  "recommended_action": "proceed_with_caution|reject|further_investigation",
  "confidence": 0.78
}

【待验证叙事】
{narrative_content}

【价格数据】
{price_data}

【传播数据】
{propagation_data}
```

---

## 9. 总结与建议

### 9.1 已验证可行（基于文献/实践）

| 技术/方法 | 验证来源 | 可信度 |
|-----------|----------|--------|
| 叙事SIR模型 | Bybee et al. (2023) | ★★★★★ |
| FinBERT情感分析 | 多篇实证研究 | ★★★★★ |
| 政策叙事冲击效应 | 国内多项研究 | ★★★★☆ |
| LLM叙事提取 | QuantAgents (2025) | ★★★★☆ |
| A→H传导时滞 | 南向资金研究 | ★★★★☆ |

### 9.2 理论推测（需实盘验证）

| 假设/方法 | 理论基础 | 验证状态 |
|-----------|----------|----------|
| 多叙事交织波动率模型 | 复杂系统理论 | 待验证 |
| 假叙事实时检测 | 异常检测理论 | 待验证 |
| 隐喻理解增强 | NLP前沿 | 待验证 |
| 多Agent决策 | AutoGen框架 | 待验证 |

### 9.3 实施建议

1. **MVP阶段（1-2月）**:
   - 实现基础数据管道
   - 集成FinBERT情感分析
   - 规则引擎信号生成
   - 模拟交易验证

2. **迭代阶段（3-6月）**:
   - 引入LLM叙事提取
   - 构建Few-shot示例库
   - 实现基础验证层
   - 小资金实盘测试

3. **成熟阶段（6-12月）**:
   - 多Agent决策系统
   - 假叙事检测上线
   - A+H跨市场信号
   - 规模化实盘运行

---

*文档生成时间: 2025年1月*  
*版本: v1.0*  
*作者: ANTS系统架构团队*
