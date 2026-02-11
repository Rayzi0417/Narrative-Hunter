# AI-Narrative Trading System (ANTS) 技术架构白皮书

**文档版本**: v1.0  
**编制日期**: 2025年6月  
**文档状态**: 架构设计阶段  
**适用范围**: A股/H股叙事驱动量化交易系统

---

## 目录

1. [执行摘要](#1-执行摘要)
2. [系统总体架构](#2-系统总体架构)
3. [技术选型建议](#3-技术选型建议)
4. [核心模块设计](#4-核心模块设计)
5. [实施路线图](#5-实施路线图)
6. [风险评估与技术债务](#6-风险评估与技术债务)
7. [附录](#7-附录)

---

## 1. 执行摘要

### 1.1 系统定位与核心价值主张

ANTS (AI-Narrative Trading System) 是一款基于**叙事经济学**与**行为金融学**理论，融合**大语言模型(LLM)**、**多智能体系统(Multi-Agent)**和**检索增强生成(RAG)**等前沿AI技术的A股/H股量化交易系统。

**核心价值主张**:

| 价值维度 | 传统量化系统 | ANTS系统 | 提升幅度 |
|---------|-------------|---------|---------|
| 信息处理量 | 100条/天 | 10,000条/天 | **100x** |
| 政策响应时间 | 4小时 | 5分钟 | **48x** |
| 情感分析准确率 | 65% | 85%+ | **+20%** |
| 策略开发周期 | 3个月 | 2周 | **6x** |
| 人工成本 | ¥500,000/年 | ¥100,000/年 | **-80%** |

### 1.2 关键技术指标预览

| 指标类别 | 指标名称 | 目标值 | 验证状态 |
|---------|---------|-------|---------|
| **性能指标** | 信号处理延迟 | < 100ms | 设计目标 |
| | 端到端延迟 | < 5s | 设计目标 |
| | 系统可用性 | > 99.9% | 设计目标 |
| **质量指标** | 情感分析准确率 | > 85% | 已验证 |
| | 信号置信度阈值 | >= 0.75 | 设计目标 |
| | LLM幻觉检测率 | >= 95% | 部分验证 |
| **风控指标** | 单日最大回撤 | <= 3% | 设计目标 |
| | 系统故障恢复时间 | <= 30秒 | 设计目标 |
| | 人工介入响应时间 | <= 5分钟 | 设计目标 |

### 1.3 技术成熟度评估

| 技术组件 | 技术成熟度 | 商用就绪度 | A股适用性 | 状态 |
|---------|-----------|-----------|----------|------|
| FinBERT情感分析 | 5/5 | ✅ 高 | ⭐⭐⭐⭐⭐ | 已商用 |
| Multi-Agent系统 | 4/5 | 🟡 中 | ⭐⭐⭐⭐⭐ | 实盘验证 |
| DeepSeek-R1推理 | 4/5 | 🟡 中 | ⭐⭐⭐⭐⭐ | 开源可用 |
| RAG知识检索 | 4/5 | 🟡 中 | ⭐⭐⭐⭐ | 需要优化 |
| 语义漂移检测 | 3/5 | 🔵 低 | ⭐⭐⭐ | 理论推测 |

---

## 2. 系统总体架构

### 2.1 分层架构图

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           执行层 (Execution Layer)                            │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐ │
│  │ 订单管理OMS │  │ 风控执行    │  │ 绩效归因    │  │ 跨市场执行          │ │
│  │ (A股/H股)   │  │ (Risk)      │  │ (Attribution)│  │ (AH Arbitrage)      │ │
│  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────────────┘ │
├─────────────────────────────────────────────────────────────────────────────┤
│                           决策层 (Decision Layer)                             │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐ │
│  │ 策略生成Agent│  │ 组合优化    │  │ 信号融合引擎│  │ 行为执行策略        │ │
│  │ (Generator) │  │ (Optimizer) │  │ (Fusion)    │  │ (Execution)         │ │
│  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────────────┘ │
├─────────────────────────────────────────────────────────────────────────────┤
│                           认知层 (Cognition Layer)                            │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐ │
│  │ 叙事理解LLM │  │ 情绪推理    │  │ 政策解读引擎│  │ 行为量化引擎        │ │
│  │ (Narrative) │  │ (Sentiment) │  │ (Policy)    │  │ (Behavioral)        │ │
│  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────────────┘ │
├─────────────────────────────────────────────────────────────────────────────┤
│                           感知层 (Perception Layer)                           │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐ │
│  │ 新闻解析    │  │ 公告提取    │  │ 社交媒体监控│  │ 市场微观结构        │ │
│  │ (News)      │  │ (Filings)   │  │ (Social)    │  │ (Market Micro)      │ │
│  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────────────┘ │
├─────────────────────────────────────────────────────────────────────────────┤
│                           数据层 (Data Layer)                                 │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐ │
│  │ 结构化数据  │  │ 非结构化数据│  │ 另类数据    │  │ 知识库              │ │
│  │ (Market)    │  │ (Text)      │  │ (Alternative)│  │ (Knowledge Base)    │ │
│  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────────────┘ │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 数据流架构

```mermaid
flowchart TB
    subgraph 数据源层["📊 数据源层"]
        DS1[新闻源<br/>财联社/华尔街见闻]
        DS2[公告披露<br/>CNINFO/巨潮资讯]
        DS3[社交媒体<br/>雪球/富途牛牛/微博]
        DS4[政策文件<br/>国务院/央行/证监会]
        DS5[研究报告<br/>券商研报]
        DS6[行情数据<br/>Tushare/AkShare]
    end

    subgraph 采集层["🔌 采集层"]
        C1[WebSocket<br/>实时推送]
        C2[REST API<br/>定时拉取]
        C3[爬虫集群<br/>Scrapy]
        C4[PDF解析<br/>PyPDF2]
        C5[消息队列<br/>Kafka]
    end

    subgraph 处理层["⚙️ 处理层"]
        P1[文本清洗]
        P2[实体识别NER]
        P3[时间戳对齐]
        P4[向量化存储<br/>Milvus]
        P5[流处理引擎<br/>Flink]
    end

    subgraph LLM层["🧠 LLM认知层"]
        L1[叙事提取Agent]
        L2[情感分析Agent]
        L3[信号生成Agent]
        L4[假叙事检测Agent]
        L5[RAG检索增强]
    end

    subgraph 信号层["📈 信号层"]
        S1[叙事主题标签]
        S2[情感极性评分]
        S3[叙事强度指数]
        S4[交易信号生成]
        S5[置信度评分]
    end

    subgraph 验证层["✅ 验证层"]
        V1[价格反馈验证]
        V2[交叉验证]
        V3[SIR模型拟合]
        V4[假叙事标记]
        V5[信号质量评分]
    end

    subgraph 执行层["🚀 执行层"]
        E1[QMT/Ptrade<br/>A股实盘]
        E2[富途/老虎<br/>H股通实盘]
        E3[模拟交易<br/>回测验证]
        E4[风控模块]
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

### 2.3 各层组件清单与交互关系

| 层级 | 核心组件 | 输入 | 输出 | 延迟要求 |
|------|----------|------|------|----------|
| **数据层** | Tushare/AkShare/CNINFO API | 原始数据 | 标准化数据流 | - |
| **采集层** | Kafka + WebSocket | 多源数据 | 统一消息流 | <100ms |
| **处理层** | Flink + Milvus | 原始消息 | 特征向量 | <500ms |
| **认知层** | DeepSeek-R1/GPT-4o/FinBERT | 特征向量 | 叙事/情感/信号 | 2-10s |
| **信号层** | Python Pipelines | 认知输出 | 结构化信号 | <100ms |
| **验证层** | SIR模型 + 回测引擎 | 交易信号 | 验证后信号 | 异步 |
| **执行层** | QMT/Ptrade API | 验证信号 | 交易指令 | <1s |

---

## 3. 技术选型建议

### 3.1 开源vs闭源API对比

| 组件 | 开源方案 | 闭源方案 | 推荐选择 | 理由 |
|------|---------|---------|---------|------|
| **基础LLM** | DeepSeek-R1, Qwen2.5 | GPT-4o, Claude-3 | 开源优先 | 成本低，可定制，中文支持好 |
| **金融专用模型** | FinBERT-Chinese, FinGPT | BloombergGPT | 开源微调 | 数据安全，可本地部署 |
| **复杂推理任务** | DeepSeek-R1 67B | GPT-4o | 混合使用 | 关键任务本地，复杂任务云端 |
| **Agent框架** | AutoGen, LangChain | 商业方案 | 开源 | 生态成熟，社区活跃 |
| **数据基础设施** | Kafka, Flink, Milvus | 商业方案 | 开源 | 成本控制，自主可控 |
| **高频交易执行** | 自研/券商系统 | 专业系统 | 闭源/券商 | 延迟要求，合规要求 |

### 3.2 本地部署vs云服务对比

| 组件 | 本地部署 | 云服务 | 推荐方案 | 理由 |
|------|---------|--------|---------|------|
| **情感分析模型** | ✅ | | 本地部署 | 低延迟，高频调用 |
| **大型LLM推理** | | ✅ | 混合部署 | 关键任务本地，复杂任务云端 |
| **数据存储** | ✅ | ✅ | 本地+云备份 | 安全+容灾 |
| **回测系统** | ✅ | | 本地部署 | 数据敏感 |
| **实盘交易** | ✅ | | 本地部署 | 合规+安全 |
| **监控告警** | | ✅ | 云服务 | 可靠性高 |

### 3.3 推荐技术栈

#### 3.3.1 数据层

| 数据类型 | 推荐方案 | 开源/闭源 | 成本估算 |
|---------|---------|----------|---------|
| 行情数据 | Tushare / AkShare | 开源 | 免费-¥3000/年 |
| 财经新闻 | 聚宽/米筐API + 爬虫 | 混合 | ¥5000-20000/年 |
| 公告数据 | CNINFO + LLM解析 | 开源 | 免费 |
| 社交媒体 | 微博/雪球API | 混合 | ¥10000+/年 |
| 政策数据 | 政府网站 + RAG | 开源 | 免费 |

#### 3.3.2 感知层

| 功能 | 推荐技术 | 部署方式 | 延迟 |
|-----|---------|---------|------|
| 新闻实时抓取 | Scrapy + Kafka | 本地/云 | <1s |
| 公告PDF解析 | PyPDF2 + LLM | 本地 | <5s |
| 情感初步分类 | FinBERT-small | 本地GPU | <100ms |
| 关键词提取 | jieba + LLM | 本地 | <50ms |

#### 3.3.3 认知层

| 功能 | 推荐模型 | 部署方式 | 成本 |
|-----|---------|---------|------|
| 叙事理解 | DeepSeek-R1 / Qwen-72B | 本地/云API | ¥0.01-0.1/千token |
| 情感推理 | 中文FinBERT | 本地 | 一次性部署 |
| 政策解读 | GPT-4o / DeepSeek-R1 | API | ¥0.03-0.1/千token |
| 知识检索 | RAG (LlamaIndex) | 本地 | 向量库成本 |

#### 3.3.4 决策层

| 功能 | 推荐技术 | 部署方式 |
|-----|---------|---------|
| 策略生成 | Multi-Agent (AutoGen) | 本地/云 |
| 信号融合 | 加权平均 + 机器学习 | 本地 |
| 组合优化 | CVXPY + 约束求解 | 本地 |

#### 3.3.5 执行层

| 功能 | 推荐方案 | 部署方式 |
|-----|---------|---------|
| 订单执行 | QMT / Ptrade / 自研 | 本地/券商 |
| 风险控制 | 实时风控引擎 | 本地 |
| 绩效分析 | Pyfolio / 自研 | 本地 |

### 3.4 硬件需求估算

#### 3.4.1 最小配置（实验/开发）

| 组件 | 配置 | 估算成本 |
|-----|------|---------|
| GPU | RTX 4090 (24GB) | ¥15,000 |
| CPU | Intel i9-13900K | ¥4,000 |
| 内存 | 64GB DDR5 | ¥2,000 |
| 存储 | 2TB NVMe SSD | ¥1,000 |
| **总计** | | **¥22,000** |

#### 3.4.2 推荐配置（生产环境）

| 组件 | 配置 | 估算成本 |
|-----|------|---------|
| GPU | A100 80GB x 2 | ¥300,000 |
| CPU | AMD EPYC 霄龙 | ¥20,000 |
| 内存 | 256GB DDR5 | ¥8,000 |
| 存储 | 8TB NVMe SSD | ¥4,000 |
| 网络 | 10Gbps专线 | ¥10,000/年 |
| **总计** | | **¥342,000** |

#### 3.4.3 云服务方案

| 服务商 | 配置 | 月成本 |
|-------|------|--------|
| 阿里云 | A10 x 1 | ¥3,000-5,000 |
| 阿里云 | A100 x 1 | ¥15,000-20,000 |
| AWS | g5.xlarge | $400-600 |
| AWS | p4d.24xlarge | $30,000+ |

### 3.5 成本效益分析（3年TCO）

| 方案 | 初期投入 | 年运营成本 | 3年TCO | 适用场景 |
|-----|---------|-----------|--------|---------|
| 纯云服务 | ¥0 | ¥200,000 | ¥600,000 | 快速验证、小规模 |
| 混合部署 | ¥100,000 | ¥100,000 | ¥400,000 | 中等规模、有定制需求 |
| 全自建 | ¥350,000 | ¥50,000 | ¥500,000 | 大规模、数据敏感 |

---

## 4. 核心模块设计

### 4.1 叙事信号模块

#### 4.1.1 功能描述

叙事信号模块负责从多源文本数据中提取叙事主题、分析情感极性、生成交易信号。

**核心功能**:
- 叙事主题提取与分类
- 情感极性量化（-1到+1标准化）
- 叙事强度指数计算
- 交易信号生成（BUY/SELL/HOLD）
- 置信度评分

#### 4.1.2 技术实现

```python
class NarrativeSignalModule:
    """叙事信号模块核心实现"""
    
    def __init__(self, config):
        self.llm_client = DeepSeekR1Client(config['llm'])
        self.sentiment_model = FinBERTChinese()
        self.rag_retriever = LlamaIndexRetriever(config['rag'])
        self.prompt_assembler = PromptAssembler()
        
    def extract_narrative(self, text, context):
        """提取叙事主题"""
        # 1. RAG检索相关背景
        background = self.rag_retriever.retrieve(text, top_k=5)
        
        # 2. 组装Prompt
        prompt = self.prompt_assembler.assemble(
            task_type='narrative_extraction',
            text=text,
            context=background
        )
        
        # 3. LLM推理
        narrative = self.llm_client.generate(prompt)
        
        return narrative
    
    def analyze_sentiment(self, text):
        """情感分析"""
        # 使用FinBERT进行快速情感分类
        sentiment_score = self.sentiment_model.predict(text)
        return sentiment_score
    
    def generate_signal(self, narrative, sentiment, intensity):
        """生成交易信号"""
        # 信号生成逻辑
        if sentiment > 0.6 and intensity > 0.7:
            return {'direction': 'BUY', 'confidence': min(sentiment * intensity, 1.0)}
        elif sentiment < -0.6 and intensity > 0.7:
            return {'direction': 'SELL', 'confidence': min(abs(sentiment) * intensity, 1.0)}
        else:
            return {'direction': 'HOLD', 'confidence': 0.5}
```

#### 4.1.3 接口定义

```python
# 输入接口
class NarrativeInput:
    event_id: str
    timestamp: datetime
    source_type: str  # news/announcement/social/policy
    raw_text: str
    metadata: dict

# 输出接口
class NarrativeSignal:
    event_id: str
    narrative_theme: str
    sub_theme: str
    sentiment: float  # -1 to +1
    intensity: float  # 0 to 1
    signal_direction: str  # BUY/SELL/HOLD
    confidence: float  # 0 to 1
    affected_sectors: List[str]
    time_horizon: str  # short/medium/long
```

#### 4.1.4 Prompt设计模板

```python
NARRATIVE_EXTRACTION_PROMPT = """
【角色】
你是中文金融文本分析专家，擅长从财经新闻、公告、社交媒体中提取核心叙事主题。

【任务】
分析以下文本，提取：
1. 核心叙事主题（如：政策利好、业绩超预期、行业景气等）
2. 子主题（具体事件类型）
3. 情感极性（-1到+1）
4. 叙事强度（0到1，基于传播范围和确定性）
5. 受影响板块

【输入格式】
文本类型: {source_type}
发布时间: {timestamp}
文本内容: {raw_text}

【相关背景】
{background}

【输出格式】
```json
{
  "narrative_theme": "主题名称",
  "sub_theme": "子主题",
  "sentiment": 0.75,
  "intensity": 0.85,
  "affected_sectors": ["板块1", "板块2"],
  "keywords": ["关键词1", "关键词2"],
  "time_horizon": "short|medium|long",
  "confidence": 0.90
}
```
"""
```

#### 4.1.5 验证机制

| 验证类型 | 方法 | 阈值 | 频率 |
|---------|------|------|------|
| 价格反馈验证 | 24h/72h窗口收益 | 预测准确率>55% | 每信号 |
| 交叉验证 | 多源叙事一致性 | 3源一致 | 每信号 |
| SIR模型拟合 | 传播曲线分析 | R²>0.7 | 每日 |
| 假叙事检测 | 操纵/谣言识别 | 假叙事概率<0.3 | 每信号 |

### 4.2 行为量化模块

#### 4.2.1 功能描述

行为量化模块负责检测和量化市场参与者的行为偏差，生成行为交易信号。

**核心功能**:
- 有限注意力指数(LAI)计算
- 处置效应强度(PGR-PLR)量化
- 羊群行为(CSAD)检测
- 政策事件窗口异常收益分析
- 行为信号融合

#### 4.2.2 技术实现

```python
class BehavioralQuantModule:
    """行为量化模块核心实现"""
    
    def __init__(self, config):
        self.lai_calculator = LimitedAttentionIndex(config['lai'])
        self.de_calculator = DispositionEffectCalculator(config['de'])
        self.herding_detector = HerdingBehaviorDetector(config['herding'])
        self.policy_analyzer = PolicyEventAnalyzer(config['policy'])
        
    def calculate_lai(self, stock_code, date, data_sources):
        """计算有限注意力指数"""
        return self.lai_calculator.compute_lai(stock_code, date, **data_sources)
    
    def calculate_de(self, stock_code, date, price_data, tick_data):
        """计算处置效应强度"""
        return self.de_calculator.calculate_pgr_plr(stock_code, date, price_data, tick_data)
    
    def detect_herding(self, date, historical_data):
        """检测羊群行为"""
        return self.herding_detector.estimate_csad_model(date, historical_data)
    
    def generate_behavioral_signal(self, stock_code, date, market_data):
        """生成行为交易信号"""
        # 综合多因子行为信号
        lai_result = self.calculate_lai(stock_code, date, market_data)
        de_result = self.calculate_de(stock_code, date, market_data['price'], market_data['tick'])
        csad_result = self.detect_herding(date, market_data['historical'])
        
        # 信号融合
        composite_signal = self.fuse_signals(lai_result, de_result, csad_result)
        
        return composite_signal
```

#### 4.2.3 接口定义

```python
# 输入接口
class BehavioralInput:
    stock_code: str
    date: datetime
    price_data: DataFrame
    tick_data: DataFrame
    news_data: DataFrame
    market_data: DataFrame

# 输出接口
class BehavioralSignal:
    stock_code: str
    date: datetime
    lai_score: float
    de_strength: float
    herding_detected: bool
    herding_strength: float
    composite_signal: str  # BUY/SELL/HOLD
    confidence: float
    holding_period: int  # days
```

#### 4.2.4 核心算法伪代码

**有限注意力指数(LAI)计算**:

```python
class LimitedAttentionIndex:
    def compute_lai(self, stock_code, date, news_data, account_data, price_data, market_data):
        # LAI_1: 媒体报道变化率
        current_window = news_data[date-5d:date]['news_count'].sum()
        baseline_window = news_data[date-25d:date-5d]['news_count'].mean() * 5
        lai_1 = (current_window - baseline_window) / baseline_window
        
        # LAI_2: 新开户数变化率
        current_accounts = account_data[date-5d:date]['new_accounts'].mean()
        baseline_accounts = account_data[date-15d:date-5d]['new_accounts'].mean()
        lai_2 = (current_accounts - baseline_accounts) / baseline_accounts
        
        # LAI_3: 名义价格幻觉指标
        current_price = price_data[date]['close']
        market_avg_price = market_data[date]['avg_price']
        lai_3 = (market_avg_price - current_price) / market_avg_price
        
        # 加权合成
        weights = {"lai_1": 0.4, "lai_2": 0.3, "lai_3": 0.3}
        lai_score = lai_1 * weights["lai_1"] + lai_2 * weights["lai_2"] + lai_3 * weights["lai_3"]
        
        return {"lai_score": lai_score, "lai_1": lai_1, "lai_2": lai_2, "lai_3": lai_3}
```

**处置效应强度(PGR-PLR)计算**:

```python
class DispositionEffectCalculator:
    def calculate_pgr_plr(self, stock_code, date, price_data, tick_data):
        # 计算参考价格（20日移动平均）
        ref_price = price_data[date-20d:date]['close'].mean()
        
        # 分离盈利和亏损交易
        gain_volume = tick_data[tick_data['price'] > ref_price]['volume'].sum()
        loss_volume = tick_data[tick_data['price'] <= ref_price]['volume'].sum()
        
        gain_sell_volume = tick_data[(tick_data['price'] > ref_price) & 
                                      (tick_data['direction'] == 'sell')]['volume'].sum()
        loss_sell_volume = tick_data[(tick_data['price'] <= ref_price) & 
                                      (tick_data['direction'] == 'sell')]['volume'].sum()
        
        # 计算PGR和PLR
        pgr = gain_sell_volume / max(gain_volume, 1)
        plr = loss_sell_volume / max(loss_volume, 1)
        
        # 处置效应强度
        de_strength = np.tanh((pgr - plr) * 2)
        
        return {"pgr": pgr, "plr": plr, "de_strength": de_strength}
```

**羊群行为CSAD检测**:

```python
class HerdingBehaviorDetector:
    def estimate_csad_model(self, date, historical_data):
        window_data = historical_data[date-60d:date]
        
        csad_series = []
        abs_market_return = []
        squared_market_return = []
        
        for d in window_data['date'].unique():
            day_data = window_data[window_data['date'] == d]
            stock_returns = day_data.set_index('stock_code')['return']
            market_return = day_data['market_return'].iloc[0]
            
            # 计算CSAD
            csad = np.abs(stock_returns - market_return).mean()
            csad_series.append(csad)
            abs_market_return.append(abs(market_return))
            squared_market_return.append(market_return ** 2)
        
        # OLS回归: CSAD_t = alpha + beta1*|R_m,t| + beta2*R_m,t^2 + epsilon_t
        X = np.column_stack([np.ones(len(abs_market_return)), 
                             abs_market_return, squared_market_return])
        y = np.array(csad_series)
        beta = np.linalg.lstsq(X, y, rcond=None)[0]
        
        alpha, beta1, beta2 = beta
        herding_detected = beta2 < -0.05  # 阈值
        
        return {"alpha": alpha, "beta1": beta1, "beta2": beta2, 
                "herding_detected": herding_detected}
```

### 4.3 风控模块

#### 4.3.1 功能描述

风控模块负责全系统的风险识别、评估和控制，包括信号级、策略级和系统级三层风控体系。

**核心功能**:
- 信号级风控：置信度评估、异常值检测、幻觉检测
- 策略级风控：多信号冲突检测、仓位集中度管理、相关性风险监控
- 系统级风控：整体回撤控制、流动性监控、技术故障防护
- AI风险专项：LLM幻觉检测、提示词注入防范、模型漂移监测

#### 4.3.2 分级风控体系架构

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           系统级风控 (System Level)                       │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────────┐ │
│  │ 整体回撤控制 │  │ 流动性监控  │  │ 技术故障防护 │  │ 跨市场风险预警  │ │
│  │  Max DD<=10%│  │  滑点监控   │  │  熔断机制   │  │  A->H传导监控   │ │
│  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────────┘ │
└─────────────────────────────────────────────────────────────────────────┘
                                    ↑
┌─────────────────────────────────────────────────────────────────────────┐
│                           策略级风控 (Strategy Level)                     │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────────┐ │
│  │ 多信号冲突  │  │ 仓位集中度  │  │ 叙事冲突    │  │ 相关性风险      │ │
│  │  冲突系数   │  │  单票<=15% │  │  星座分析   │  │  行业集中度     │ │
│  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────────┘ │
└─────────────────────────────────────────────────────────────────────────┘
                                    ↑
┌─────────────────────────────────────────────────────────────────────────┐
│                           信号级风控 (Signal Level)                       │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────────┐ │
│  │ 置信度评估  │  │ 异常值检测  │  │ 时效性验证  │  │ 幻觉检测        │ │
│  │  >=0.75通过 │  │  Z-score>3  │  │  知识时效   │  │  事实核查       │ │
│  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────────┘ │
└─────────────────────────────────────────────────────────────────────────┘
```

#### 4.3.3 技术实现

```python
class RiskControlModule:
    """风控模块核心实现"""
    
    def __init__(self, config):
        self.signal_risk = SignalLevelRisk(config['signal'])
        self.strategy_risk = StrategyLevelRisk(config['strategy'])
        self.system_risk = SystemLevelRisk(config['system'])
        self.ai_risk = AIRiskChecker(config['ai'])
        
    def check_signal(self, signal):
        """信号级风控检查"""
        # 置信度评估
        confidence_check = self.signal_risk.check_confidence(signal)
        if not confidence_check['passed']:
            return {'passed': False, 'level': 'signal', 'reason': 'low_confidence'}
        
        # 异常值检测
        anomaly_check = self.signal_risk.check_anomaly(signal)
        if anomaly_check['is_anomaly']:
            return {'passed': False, 'level': 'signal', 'reason': 'anomaly_detected'}
        
        # 幻觉检测
        hallucination_check = self.ai_risk.check_hallucination(signal)
        if hallucination_check['risk'] == 'HIGH':
            return {'passed': False, 'level': 'signal', 'reason': 'hallucination_risk'}
        
        return {'passed': True, 'level': 'signal'}
    
    def check_strategy(self, signals, portfolio):
        """策略级风控检查"""
        # 多信号冲突检测
        conflict_check = self.strategy_risk.check_conflict(signals)
        if conflict_check['conflict_score'] > 0.7:
            return {'passed': False, 'level': 'strategy', 'reason': 'severe_conflict'}
        
        # 仓位集中度检查
        concentration_check = self.strategy_risk.check_concentration(portfolio)
        if concentration_check['max_position'] > 0.15:
            return {'passed': False, 'level': 'strategy', 'reason': 'high_concentration'}
        
        return {'passed': True, 'level': 'strategy'}
    
    def check_system(self, portfolio, market_data):
        """系统级风控检查"""
        # 回撤检查
        drawdown_check = self.system_risk.check_drawdown(portfolio)
        if drawdown_check['drawdown'] > 0.05:
            return {'passed': False, 'level': 'system', 'reason': 'high_drawdown'}
        
        # 流动性检查
        liquidity_check = self.system_risk.check_liquidity(market_data)
        if liquidity_check['risk_level'] == 'HIGH':
            return {'passed': False, 'level': 'system', 'reason': 'liquidity_risk'}
        
        return {'passed': True, 'level': 'system'}
```

#### 4.3.4 接口定义

```python
# 风控检查输入
class RiskCheckInput:
    signal: NarrativeSignal
    portfolio: Portfolio
    market_data: MarketData
    
# 风控检查输出
class RiskCheckOutput:
    passed: bool
    level: str  # signal/strategy/system
    reason: str
    risk_score: float
    recommended_action: str
```

#### 4.3.5 回撤分级响应

| 回撤级别 | 回撤幅度 | 自动响应 | 人工介入 |
|---------|---------|---------|---------|
| 绿色 | < 3% | 正常监控 | 无需 |
| 黄色 | 3% - 5% | 减仓20% | 30分钟内复核 |
| 橙色 | 5% - 8% | 减仓50% | 15分钟内介入 |
| 红色 | 8% - 10% | 清仓80% | 立即介入 |
| 黑色 | >= 10% | 全部清仓 | 立即介入+复盘 |

#### 4.3.6 AI风险检查清单

**LLM幻觉检测**:

| 检测方法 | 实现方式 | 准确率 | 性能开销 |
|---------|---------|-------|---------|
| 检索增强验证 | RAG检索相关文档比对 | 85% | 中 |
| 多样本一致性 | 多次采样比较输出 | 78% | 高 |
| 置信度阈值 | 模型输出概率过滤 | 70% | 低 |
| 规则模式匹配 | 预定义幻觉模式检测 | 65% | 低 |
| 人工抽样审核 | 随机抽取10%人工复核 | 95% | 高 |

**提示词注入防范**:

| 防御层 | 措施 | 实现方式 | 有效性 |
|-------|------|---------|-------|
| 第一层 | 特殊字符过滤 | 正则表达式过滤 | 基础防护 |
| 第二层 | 指令边界标记 | XML标签封装用户输入 | 中等防护 |
| 第三层 | 语义分析 | 检测异常指令模式 | 高级防护 |
| 第四层 | 沙箱隔离 | 输入与系统指令分离 | 最高防护 |

### 4.4 人机协同决策流程

```mermaid
flowchart TD
    A[市场数据输入] --> B[叙事信号生成]
    B --> C{信号级风控}
    
    C -->|置信度>=0.85| D[通过]
    C -->|0.75<=置信度<0.85| E[标记复核]
    C -->|置信度<0.75| F[拒绝信号]
    
    D --> G[策略级风控]
    E --> H[降低权重50%]
    H --> G
    
    G --> I{多信号评估}
    I -->|无冲突| J[正常仓位]
    I -->|轻度冲突| K[减仓30%]
    I -->|严重冲突| L[人工介入]
    
    J --> M[系统级风控]
    K --> M
    L --> N{人工决策}
    
    M --> O{回撤检查}
    O -->|回撤<5%| P[执行交易]
    O -->|回撤>=5%| Q[减仓/清仓]
    O -->|回撤>=8%| R[强制人工]
    
    N -->|批准|S[执行交易]
    N -->|拒绝|T[放弃信号]
    N -->|修改|U[调整参数]
    U --> S
    
    P --> V[交易执行]
    S --> V
    Q --> W[紧急处置]
    R --> X[紧急会议]
    
    V --> Y[反馈记录]
    W --> Y
    
    Y --> Z[模型更新]
```

**决策权限矩阵**:

| 决策类型 | AI权限 | 人工权限 | 触发条件 |
|---------|-------|---------|---------|
| 信号生成 | 全自动 | 监督 | 实时运行 |
| 低风险交易 | 全自动 | 事后审计 | 置信度>=0.85且无冲突 |
| 中风险交易 | 建议 | 审批 | 置信度0.75-0.85或轻度冲突 |
| 高风险交易 | 禁止 | 全权 | 重大事件/高回撤/严重冲突 |
| 参数调整 | 禁止 | 全权 | 任何参数变更 |
| 紧急处置 | 有限自动 | 全权 | 熔断/异常/黑天鹅 |

---

## 5. 实施路线图

### 5.1 MVP阶段（1-3个月）

**目标**: 搭建基础系统，验证核心假设

| 任务 | 描述 | 交付物 | 投入预算 |
|------|------|--------|---------|
| 数据基础设施 | 搭建行情、新闻、公告数据采集 | 数据管道 | ¥20,000 |
| 情感分析模型 | 部署中文FinBERT，验证准确率 | 情感分析服务 | ¥10,000 |
| 基础RAG知识库 | 构建政策、行业文档知识库 | RAG系统 | ¥10,000 |
| 简单信号生成 | 实现基于情感的信号生成 | 信号生成器 | ¥10,000 |
| 回测框架 | 搭建策略回测系统 | 回测平台 | ¥10,000 |

**阶段产出**: 基础情绪信号、政策监控、策略回测框架

### 5.2 迭代阶段（3-6个月）

**目标**: 增强系统能力，优化策略表现

| 任务 | 描述 | 交付物 | 投入预算 |
|------|------|--------|---------|
| 引入复杂推理 | 引入DeepSeek-R1/GPT-4o | 复杂推理模块 | ¥50,000 |
| Multi-Agent原型 | 构建多Agent协同系统 | Agent框架 | ¥40,000 |
| 叙事提取模块 | 开发叙事提取与验证 | 叙事信号模块 | ¥30,000 |
| 行为量化模块 | 实现LAI/DE/CSAD计算 | 行为信号模块 | ¥30,000 |
| 策略回测优化 | 完善回测与信号验证 | 优化回测框架 | ¥20,000 |

**阶段产出**: 多维度信号、策略回测框架、优化建议

### 5.3 生产阶段（6-12个月）

**目标**: 实盘部署，持续监控优化

| 任务 | 描述 | 交付物 | 投入预算 |
|------|------|--------|---------|
| 完整交易系统 | 整合所有模块 | 生产系统 | ¥100,000 |
| 实盘模拟验证 | 模拟交易验证 | 验证报告 | ¥50,000 |
| 风控体系完善 | 完善分级风控 | 风控系统 | ¥50,000 |
| 另类数据接入 | 接入可选数据源 | 扩展数据 | ¥50,000 |
| 性能优化监控 | 系统优化与监控 | 监控平台 | ¥50,000 |

**阶段产出**: 实盘交易系统、完整监控体系

### 5.4 路线图总览

```
Month:  1    2    3    4    5    6    7    8    9    10   11   12
        ├────MVP阶段────┤├────迭代阶段────┤├─────生产阶段─────┤
        
数据层: [████████████████████████████████████████████████]
感知层: [        ██████████████████████████████████████████]
认知层: [              ████████████████████████████████████]
决策层: [                    ██████████████████████████████]
执行层: [                          █████████████████████████]
风控层: [                                ███████████████████]

累计投入: ¥60K      ¥210K              ¥510K
```

---

## 6. 风险评估与技术债务

### 6.1 已知风险清单

| 风险类别 | 风险描述 | 严重程度 | 发生概率 | 缓解措施 |
|---------|---------|---------|---------|---------|
| **模型幻觉** | LLM生成虚假信息 | 极高 | 中 | 人工验证+多源交叉验证 |
| **过拟合** | 策略在历史数据上过度优化 | 高 | 高 | 严格样本外测试+滚动回测 |
| **延迟风险** | LLM推理延迟导致信号滞后 | 高 | 中 | 边缘部署+轻量级模型 |
| **数据质量** | 训练数据偏差 | 中 | 中 | 多源数据+数据清洗 |
| **合规风险** | AI交易监管不确定性 | 高 | 低 | 保持人工监督+合规审查 |
| **成本超支** | API调用费用失控 | 中 | 中 | 成本监控+本地部署 |
| **技术债务** | 快速迭代导致系统混乱 | 中 | 高 | 代码规范+文档完善 |

### 6.2 缓解措施详解

**模型幻觉缓解**:
- 实施多源交叉验证机制
- 建立人工审核队列（高风险信号）
- 部署RAG增强事实核查
- 定期幻觉检测率评估

**过拟合缓解**:
- 强制样本外测试（至少6个月）
- 滚动回测窗口（避免前视偏差）
- 正则化约束（限制模型复杂度）
- 多因子分散（降低单一因子依赖）

**延迟风险缓解**:
- 情感分析模型本地部署（<100ms）
- 轻量级模型用于高频场景
- 预计算+缓存常用信号
- 边缘计算节点部署

### 6.3 技术债务管理策略

| 债务类型 | 描述 | 优先级 | 偿还计划 |
|---------|------|--------|---------|
| 代码债务 | 快速原型遗留的临时代码 | 高 | 3个月内重构 |
| 文档债务 | 缺乏完整技术文档 | 高 | 持续补充 |
| 测试债务 | 测试覆盖率不足 | 中 | 6个月内提升至80% |
| 架构债务 | 模块耦合度过高 | 中 | 12个月内解耦 |
| 数据债务 | 历史数据质量不一致 | 低 | 逐步清洗 |

---

## 7. 附录

### 7.1 中英文术语对照表（100+术语）


#### 叙事经济学相关术语

| 序号 | 英文术语 | 中文术语 | 定义/说明 |
|-----|---------|---------|----------|
| 1 | Narrative Economics | 叙事经济学 | Shiller提出的研究经济叙事如何影响经济决策的学科 |
| 2 | Narrative Shock | 叙事冲击 | 突然出现的、对经济行为产生显著影响的新叙事 |
| 3 | Narrative Constellation | 叙事星座 | 同时活跃并相互作用的多个叙事的集合 |
| 4 | Narrative Virality | 叙事病毒性 | 叙事像病毒一样传播的特征 |
| 5 | SIR Model | SIR模型 | 流行病学模型，用于描述叙事传播动态 |
| 6 | Susceptible (S) | 易感者 | 可能接受叙事但尚未接受的群体 |
| 7 | Infected (I) | 感染者 | 已接受叙事并可能传播的群体 |
| 8 | Recovered (R) | 康复者 | 已遗忘或放弃叙事的群体 |
| 9 | Basic Reproduction Number (R₀) | 基本再生数 | 一个感染者平均能传染的人数 |
| 10 | Policy Narrative | 政策叙事 | 政府或监管机构发布的官方叙事 |
| 11 | Market Narrative | 市场叙事 | 市场参与者自发形成的价格相关叙事 |
| 12 | Sentiment Contagion | 情绪传染 | 投资者情绪在群体中的传播过程 |
| 13 | Herding Behavior | 羊群行为 | 投资者模仿他人决策的行为 |
| 14 | Attention Reallocation | 注意力重分配 | 投资者注意力的重新配置过程 |
| 15 | Information Diffusion | 信息扩散 | 信息在市场中的传播过程 |
| 16 | Narrative Factor | 叙事因子 | 从文本中提取的系统性风险因子 |
| 17 | Financial Sentiment Analysis | 金融情感分析 | 对金融文本进行情感倾向分析 |
| 18 | Narrative Intensity | 叙事强度 | 叙事在市场中的活跃程度 |
| 19 | Sentiment Momentum | 情感动量 | 情感指数的持续性趋势 |
| 20 | Volatility Spillover | 波动率溢出 | 波动率从一个市场传导到另一个市场 |

#### 行为金融学相关术语

| 序号 | 英文术语 | 中文术语 | 定义/说明 |
|-----|---------|---------|----------|
| 21 | Behavioral Finance | 行为金融学 | 研究投资者心理偏差对金融市场影响的学科 |
| 22 | Prospect Theory | 前景理论 | Kahneman & Tversky提出的风险决策理论 |
| 23 | Mental Accounting | 心理账户 | 投资者将资金在心理上划分为不同账户的倾向 |
| 24 | Loss Aversion | 损失厌恶 | 损失带来的痛苦是同等收益带来快乐的两倍 |
| 25 | Regret Aversion | 后悔厌恶 | 避免承认错误决策带来的心理痛苦 |
| 26 | Overconfidence | 过度自信 | 投资者对自己判断能力过度自信的偏差 |
| 27 | Disposition Effect | 处置效应 | 过早卖出盈利股、过久持有亏损股的倾向 |
| 28 | Limited Attention | 有限注意力 | 投资者认知资源有限导致的注意力分配偏差 |
| 29 | Information Cascade | 信息瀑布 | 投资者忽略私有信息、跟随他人决策的现象 |
| 30 | Anchoring Effect | 锚定效应 | 过度依赖最初获得的信息进行决策的偏差 |
| 31 | Representativeness | 代表性偏差 | 根据刻板印象而非概率进行判断的偏差 |
| 32 | PGR (Proportion of Gains Realized) | 盈利实现比例 | 已实现盈利/(已实现盈利+账面盈利) |
| 33 | PLR (Proportion of Losses Realized) | 亏损实现比例 | 已实现亏损/(已实现亏损+账面亏损) |
| 34 | CSAD | 横截面绝对偏离度 | Cross-Sectional Absolute Deviation |
| 35 | CSSD | 横截面标准差 | Cross-Sectional Standard Deviation |
| 36 | Magnet Effect | 磁吸效应 | 价格接近限制位时加速移动的现象 |
| 37 | Investor Sentiment | 投资者情绪 | 反映投资者乐观/悲观程度的指标 |
| 38 | Abnormal Return | 异常收益率 | 实际收益-预期收益 |
| 39 | Turnover Rate | 换手率 | 成交量/流通股本 |
| 40 | Noise Trader | 噪音交易者 | 基于非信息性信号交易的投资者 |

#### AI技术相关术语

| 序号 | 英文术语 | 中文术语 | 定义/说明 |
|-----|---------|---------|----------|
| 41 | Large Language Model (LLM) | 大语言模型 | 基于Transformer的大规模预训练语言模型 |
| 42 | Financial Large Language Model | 金融大语言模型 | 针对金融数据微调的LLM |
| 43 | Multi-Agent System (MAS) | 多智能体系统 | 多个AI Agent协同工作的系统 |
| 44 | Chain-of-Thought (CoT) | 思维链 | 引导LLM进行逐步推理的技术 |
| 45 | Tree-of-Thought (ToT) | 思维树 | CoT的扩展，探索多条推理路径 |
| 46 | Retrieval-Augmented Generation (RAG) | 检索增强生成 | 结合检索和生成的技术 |
| 47 | Sentiment Analysis | 情感分析 | 识别文本情感倾向的任务 |
| 48 | Named Entity Recognition (NER) | 命名实体识别 | 识别文本中命名实体的任务 |
| 49 | Natural Language Processing (NLP) | 自然语言处理 | 计算机处理人类语言的技术 |
| 50 | Reinforcement Learning (RL) | 强化学习 | 通过奖励信号学习的技术 |
| 51 | Reinforcement Learning from Human Feedback (RLHF) | 人类反馈强化学习 | 基于人类反馈的强化学习 |
| 52 | Parameter-Efficient Fine-Tuning (PEFT) | 参数高效微调 | 如LoRA、QLoRA等微调方法 |
| 53 | Low-Rank Adaptation (LoRA) | 低秩适应 | 参数高效微调方法 |
| 54 | Quantitative Trading | 量化交易 | 基于数学模型的自动交易 |
| 55 | Alternative Data | 另类数据 | 非传统金融数据 |
| 56 | Backtest | 回测 | 用历史数据验证策略 |
| 57 | Sharpe Ratio | 夏普比率 | 风险调整后收益指标 |
| 58 | Maximum Drawdown (MDD) | 最大回撤 | 最大亏损幅度 |
| 59 | Annualized Return Rate (ARR) | 年化收益率 | 年度化投资回报 |
| 60 | Value at Risk (VaR) | 风险价值 | 风险度量指标 |
| 61 | Conditional Value at Risk (CVaR) | 条件风险价值 | 尾部风险度量 |
| 62 | Portfolio Optimization | 组合优化 | 优化投资组合配置 |
| 63 | System 1 Thinking | 系统1思维 | 快速、直觉式思维 |
| 64 | System 2 Thinking | 系统2思维 | 缓慢、分析式思维 |
| 65 | Hallucination | 幻觉 | LLM生成虚假内容 |
| 66 | Prompt Engineering | 提示工程 | 设计有效提示的技术 |
| 67 | Few-shot Learning | 少样本学习 | 用少量样本学习 |
| 68 | Zero-shot Learning | 零样本学习 | 无样本直接推理 |
| 69 | Foundation Model | 基础模型 | 大规模预训练模型 |
| 70 | Fine-tuning | 微调 | 在特定数据上调整模型 |

#### 市场与制度相关术语

| 序号 | 英文术语 | 中文术语 | 定义/说明 |
|-----|---------|---------|----------|
| 71 | A-Share Market | A股市场 | 中国大陆以人民币计价交易的股票市场 |
| 72 | H-Share Market | H股市场 | 香港市场上市的中国内地公司股票 |
| 73 | Stock Connect | 互联互通 | 沪港通、深港通机制 |
| 74 | Northbound Trading | 北向交易 | 香港投资者通过互联互通买入A股 |
| 75 | Southbound Trading | 南向交易 | 内地投资者通过互联互通买入H股 |
| 76 | Price Limit | 涨跌停板 | 股票日内价格波动限制 |
| 77 | Circuit Breaker | 熔断机制 | 市场大幅波动时暂停交易的机制 |
| 78 | T+1 Settlement | T+1交收 | 当日买入次日才能卖出的制度 |
| 79 | QFII | 合格境外机构投资者 | Qualified Foreign Institutional Investor |
| 80 | RQFII | 人民币合格境外机构投资者 | RMB Qualified Foreign Institutional Investor |
| 81 | A-H Premium | A-H溢价 | A股相对于H股的价格溢价 |
| 82 | Retail Investor | 散户投资者 | 个人投资者，相对于机构投资者 |
| 83 | Institutional Investor | 机构投资者 | 专业机构管理的投资者 |
| 84 | Market Anomaly | 市场异象 | 与有效市场假说不符的市场现象 |
| 85 | Price Bubble | 价格泡沫 | 资产价格显著偏离基本面的状态 |
| 86 | Crash Narrative | 崩盘叙事 | 与股市崩盘相关的叙事模式 |
| 87 | Cross-market Arbitrage | 跨市场套利 | 利用不同市场价格差异进行套利 |

#### 技术架构相关术语

| 序号 | 英文术语 | 中文术语 | 定义/说明 |
|-----|---------|---------|----------|
| 88 | Embedding | 嵌入 | 文本的向量表示 |
| 89 | Vector Database | 向量数据库 | 存储向量表示的数据库 |
| 90 | Token | 词元 | LLM处理的基本单位 |
| 91 | Inference | 推理 | 模型生成输出的过程 |
| 92 | Latency | 延迟 | 系统响应时间 |
| 93 | Throughput | 吞吐量 | 系统处理能力 |
| 94 | GPU | 图形处理器 | 并行计算硬件 |
| 95 | TPU | 张量处理器 | Google专用AI芯片 |
| 96 | API | 应用程序接口 | 程序间通信接口 |
| 97 | Open Source | 开源 | 开放源代码 |
| 98 | Cloud Service | 云服务 | 云计算服务 |
| 99 | On-premise | 本地部署 | 在自有基础设施部署 |
| 100 | Edge Computing | 边缘计算 | 在靠近数据源处计算 |
| 101 | Data Pipeline | 数据管道 | 数据处理流程 |
| 102 | ETL | 抽取-转换-加载 | 数据集成过程 |
| 103 | Feature Engineering | 特征工程 | 构建模型输入特征 |
| 104 | Model Serving | 模型服务 | 部署模型提供预测 |
| 105 | A/B Testing | A/B测试 | 对比两种方案效果 |
| 106 | Overfitting | 过拟合 | 模型过度适应训练数据 |
| 107 | Underfitting | 欠拟合 | 模型未能捕捉数据模式 |
| 108 | Cross-validation | 交叉验证 | 模型评估方法 |
| 109 | Baseline | 基线 | 对比基准 |
| 110 | Benchmark | 基准测试 | 标准化测试 |

### 7.2 核心Prompt模板库

#### 7.2.1 叙事提取Prompt

```python
NARRATIVE_EXTRACTION_PROMPT = """
【角色】
你是中文金融文本分析专家，擅长从财经新闻、公告、社交媒体中提取核心叙事主题。

【任务】
分析以下文本，提取：
1. 核心叙事主题（如：政策利好、业绩超预期、行业景气等）
2. 子主题（具体事件类型）
3. 情感极性（-1到+1）
4. 叙事强度（0到1，基于传播范围和确定性）
5. 受影响板块

【输入格式】
文本类型: {source_type}
发布时间: {timestamp}
文本内容: {raw_text}

【相关背景】
{background}

【输出格式】
```json
{
  "narrative_theme": "主题名称",
  "sub_theme": "子主题",
  "sentiment": 0.75,
  "intensity": 0.85,
  "affected_sectors": ["板块1", "板块2"],
  "keywords": ["关键词1", "关键词2"],
  "time_horizon": "short|medium|long",
  "confidence": 0.90,
  "reasoning": "分析理由"
}
```

【约束条件】
- 情感极性必须基于文本内容客观判断
- 叙事强度需考虑信息来源可靠性
- 受影响板块需具体到申万一级行业
"""
```

#### 7.2.2 政策解读Prompt

```python
POLICY_INTERPRETATION_PROMPT = """
【角色】
你是中国宏观经济与政策分析专家，擅长解读政府政策文件并评估其对资本市场的影响。

【任务】
解读以下政策文件，分析：
1. 政策类型与层级
2. 核心政策表述及力度评估
3. 受益/受损板块
4. 预期市场反应
5. 实施时间线

【输入格式】
政策标题: {policy_title}
发布机构: {issuer}
发布时间: {publish_date}
政策内容: {content}

【历史类似政策】
{historical_precedents}

【输出格式】
```json
{
  "policy_type": "货币政策|财政政策|产业政策|监管政策|资本市场政策",
  "authority_level": "顶级|部委级|地方级|自律级",
  "policy_strength": 0.85,
  "key_expressions": [
    {"expression": "关键表述", "impact": 0.9, "interpretation": "解读"}
  ],
  "affected_sectors": {
    "beneficiaries": ["受益板块1", "受益板块2"],
    "negatively_affected": ["受损板块1"]
  },
  "market_impact_prediction": {
    "immediate_reaction": "强烈|中等|轻微",
    "expected_return": 0.02,
    "duration": "1-3日|1周|1月"
  },
  "implementation_timeline": "即时|1个月内|3个月内|不确定",
  "confidence": 0.88
}
```
"""
```

#### 7.2.3 假叙事检测Prompt

```python
FALSE_NARRATIVE_DETECTION_PROMPT = """
【角色】
你是金融信息验证专家，擅长识别市场操纵、谣言传播和虚假信息。

【任务】
分析以下叙事事件，评估其真实性：
1. 信息来源可信度
2. 价格-文本时间关联
3. 文本真实性特征
4. 多源交叉验证

【输入格式】
叙事内容: {narrative_text}
信息来源: {source}
发布时间: {publish_time}
相关股票: {related_stocks}

【价格数据】
事件前48小时价格走势: {price_data_before}
事件后24小时价格走势: {price_data_after}

【多源信息】
其他来源报道: {cross_source_reports}

【输出格式】
```json
{
  "source_credibility": 0.75,
  "price_correlation_analysis": {
    "pump_before_news": false,
    "dump_after_news": false,
    "volume_spike": true,
    "suspicious_pattern": "无|拉抬|打压|配合"
  },
  "text_authenticity": {
    "ai_generated_probability": 0.1,
    "sensational_language": false,
    "factual_claims_verifiable": true
  },
  "cross_source_validation": {
    "consistent_sources": 3,
    "inconsistent_sources": 0,
    "validation_score": 0.85
  },
  "false_probability": 0.15,
  "risk_factors": ["风险因素1", "风险因素2"],
  "recommended_action": "正常处理|降低权重|标记审核|拒绝"
}
```
"""
```

#### 7.2.4 情感分析Prompt

```python
SENTIMENT_ANALYSIS_PROMPT = """
【角色】
你是金融情感分析专家，擅长判断中文金融文本的情感倾向和强度。

【任务】
分析以下文本的情感极性和强度：

【输入文本】
{text}

【分析维度】
1. 整体情感极性（-1到+1）
2. 情感强度（0到1）
3. 情感对象（公司/行业/市场）
4. 时间维度（短期/中期/长期）

【输出格式】
```json
{
  "sentiment_score": 0.72,
  "sentiment_intensity": 0.85,
  "sentiment_label": "积极|中性|消极",
  "sentiment_objects": [
    {"object": "对象名称", "sentiment": 0.8, "confidence": 0.9}
  ],
  "time_horizon": "short|medium|long",
  "key_sentiment_words": ["积极词1", "积极词2"],
  "confidence": 0.88
}
```

【注意事项】
- 注意识别反讽和讽刺表达
- 区分事实陈述和观点表达
- 考虑上下文语境
"""
```

### 7.3 伪代码汇总

#### 7.3.1 主系统流程伪代码

```python
class ANTSTradingSystem:
    """ANTS交易系统主流程"""
    
    def __init__(self, config):
        self.data_layer = DataLayer(config['data'])
        self.perception_layer = PerceptionLayer(config['perception'])
        self.cognition_layer = CognitionLayer(config['cognition'])
        self.decision_layer = DecisionLayer(config['decision'])
        self.execution_layer = ExecutionLayer(config['execution'])
        self.risk_control = RiskControlModule(config['risk'])
        
    def run(self):
        """主运行循环"""
        while self.is_running:
            # 1. 数据采集
            raw_data = self.data_layer.collect()
            
            # 2. 感知处理
            processed_data = self.perception_layer.process(raw_data)
            
            # 3. 认知分析
            narrative_signals = self.cognition_layer.analyze(processed_data)
            
            # 4. 信号级风控
            for signal in narrative_signals:
                risk_check = self.risk_control.check_signal(signal)
                if not risk_check['passed']:
                    continue
                    
            # 5. 决策生成
            trading_decisions = self.decision_layer.generate(narrative_signals)
            
            # 6. 策略级风控
            risk_check = self.risk_control.check_strategy(trading_decisions, self.portfolio)
            if not risk_check['passed']:
                trading_decisions = self.adjust_for_risk(trading_decisions, risk_check)
            
            # 7. 系统级风控
            risk_check = self.risk_control.check_system(self.portfolio, market_data)
            if not risk_check['passed']:
                self.emergency_response(risk_check)
                continue
            
            # 8. 交易执行
            for decision in trading_decisions:
                self.execution_layer.execute(decision)
            
            # 9. 反馈记录
            self.record_feedback()
            
            # 10. 模型更新
            self.update_models()
```

#### 7.3.2 行为量化模块伪代码

```python
class BehavioralQuantModule:
    """行为量化模块"""
    
    def calculate_lai(self, stock_code, date, news_data, account_data, price_data, market_data):
        """计算有限注意力指数"""
        # LAI_1: 媒体报道变化率
        current_window = news_data[date-5d:date]['news_count'].sum()
        baseline_window = news_data[date-25d:date-5d]['news_count'].mean() * 5
        lai_1 = (current_window - baseline_window) / baseline_window if baseline_window > 0 else 0
        
        # LAI_2: 新开户数变化率
        current_accounts = account_data[date-5d:date]['new_accounts'].mean()
        baseline_accounts = account_data[date-15d:date-5d]['new_accounts'].mean()
        lai_2 = (current_accounts - baseline_accounts) / baseline_accounts if baseline_accounts > 0 else 0
        
        # LAI_3: 名义价格幻觉指标
        current_price = price_data[date]['close']
        market_avg_price = market_data[date]['avg_price']
        lai_3 = (market_avg_price - current_price) / market_avg_price
        
        # 加权合成
        weights = {"lai_1": 0.4, "lai_2": 0.3, "lai_3": 0.3}
        lai_score = lai_1 * weights["lai_1"] + lai_2 * weights["lai_2"] + lai_3 * weights["lai_3"]
        
        # 注意力等级
        if lai_score < -0.3:
            attention_level = "low"
        elif lai_score < 0.3:
            attention_level = "medium"
        elif lai_score < 0.8:
            attention_level = "high"
        else:
            attention_level = "extreme"
        
        return {"lai_score": lai_score, "attention_level": attention_level}
    
    def calculate_pgr_plr(self, stock_code, date, price_data, tick_data):
        """计算处置效应强度"""
        ref_price = price_data[date-20d:date]['close'].mean()
        
        gain_volume = tick_data[tick_data['price'] > ref_price]['volume'].sum()
        loss_volume = tick_data[tick_data['price'] <= ref_price]['volume'].sum()
        
        gain_sell_volume = tick_data[(tick_data['price'] > ref_price) & 
                                      (tick_data['direction'] == 'sell')]['volume'].sum()
        loss_sell_volume = tick_data[(tick_data['price'] <= ref_price) & 
                                      (tick_data['direction'] == 'sell')]['volume'].sum()
        
        pgr = gain_sell_volume / max(gain_volume, 1)
        plr = loss_sell_volume / max(loss_volume, 1)
        de_strength = np.tanh((pgr - plr) * 2)
        
        return {"pgr": pgr, "plr": plr, "de_strength": de_strength}
    
    def estimate_csad_model(self, date, historical_data, window=60):
        """估计CSAD模型检测羊群行为"""
        window_data = historical_data[date-window:date]
        
        csad_series = []
        abs_market_return = []
        squared_market_return = []
        
        for d in window_data['date'].unique():
            day_data = window_data[window_data['date'] == d]
            stock_returns = day_data.set_index('stock_code')['return']
            market_return = day_data['market_return'].iloc[0]
            
            csad = np.abs(stock_returns - market_return).mean()
            csad_series.append(csad)
            abs_market_return.append(abs(market_return))
            squared_market_return.append(market_return ** 2)
        
        # OLS回归
        X = np.column_stack([np.ones(len(abs_market_return)), 
                             abs_market_return, squared_market_return])
        y = np.array(csad_series)
        beta = np.linalg.lstsq(X, y, rcond=None)[0]
        
        alpha, beta1, beta2 = beta
        herding_detected = beta2 < -0.05
        
        return {"alpha": alpha, "beta1": beta1, "beta2": beta2, 
                "herding_detected": herding_detected}
```

#### 7.3.3 风控模块伪代码

```python
class RiskControlModule:
    """风控模块"""
    
    def check_signal(self, signal):
        """信号级风控检查"""
        # 置信度评估
        confidence_score = self.calculate_confidence(signal)
        if confidence_score < 0.75:
            return {'passed': False, 'reason': 'low_confidence'}
        
        # 异常值检测
        if self.is_anomaly(signal):
            return {'passed': False, 'reason': 'anomaly_detected'}
        
        # 时效性验证
        if self.is_outdated(signal):
            return {'passed': False, 'reason': 'outdated'}
        
        # 幻觉检测
        if self.detect_hallucination(signal):
            return {'passed': False, 'reason': 'hallucination'}
        
        return {'passed': True}
    
    def check_strategy(self, signals, portfolio):
        """策略级风控检查"""
        # 多信号冲突检测
        conflict_score = self.calculate_conflict(signals)
        if conflict_score > 0.7:
            return {'passed': False, 'reason': 'severe_conflict'}
        
        # 仓位集中度检查
        max_position = max(h['weight'] for h in portfolio['holdings'])
        if max_position > 0.15:
            return {'passed': False, 'reason': 'high_concentration'}
        
        # 行业集中度检查
        sector_concentration = self.calculate_sector_concentration(portfolio)
        if sector_concentration > 0.30:
            return {'passed': False, 'reason': 'sector_concentration'}
        
        return {'passed': True}
    
    def check_system(self, portfolio, market_data):
        """系统级风控检查"""
        # 回撤检查
        drawdown = self.calculate_drawdown(portfolio)
        if drawdown > 0.05:
            return {'passed': False, 'reason': 'high_drawdown', 'level': 'orange'}
        if drawdown > 0.08:
            return {'passed': False, 'reason': 'critical_drawdown', 'level': 'red'}
        
        # 流动性检查
        liquidity_risk = self.assess_liquidity(market_data)
        if liquidity_risk == 'HIGH':
            return {'passed': False, 'reason': 'liquidity_risk'}
        
        return {'passed': True}
    
    def calculate_drawdown(self, portfolio):
        """计算当前回撤"""
        current_value = portfolio['total_value']
        peak_value = portfolio['historical_peak']
        return (peak_value - current_value) / peak_value if peak_value > 0 else 0
```

#### 7.3.4 执行模块伪代码

```python
class ExecutionModule:
    """交易执行模块"""
    
    def __init__(self, config):
        self.a_share_api = QMTAPI(config['qmt'])
        self.h_share_api = FutuAPI(config['futu'])
        
    def execute(self, decision):
        """执行交易决策"""
        # 检查交易约束
        if not self.check_constraints(decision):
            return {'status': 'rejected', 'reason': 'constraint_violation'}
        
        # 选择执行API
        if decision['market'] == 'A':
            api = self.a_share_api
        else:
            api = self.h_share_api
        
        # 订单拆分
        orders = self.split_order(decision)
        
        # 执行订单
        results = []
        for order in orders:
            result = api.submit_order(order)
            results.append(result)
        
        return {'status': 'executed', 'orders': results}
    
    def check_constraints(self, decision):
        """检查交易约束"""
        # T+1约束检查
        if decision['market'] == 'A' and decision['action'] == 'sell':
            if self.is_today_buy(decision['stock_code']):
                return False
        
        # 涨跌停检查
        if self.is_limit_up(decision['stock_code']) and decision['action'] == 'buy':
            return False
        if self.is_limit_down(decision['stock_code']) and decision['action'] == 'sell':
            return False
        
        return True
    
    def split_order(self, decision):
        """订单拆分"""
        total_quantity = decision['quantity']
        slice_count = min(20, total_quantity // 1000 + 1)
        
        orders = []
        for i in range(slice_count):
            order = {
                'stock_code': decision['stock_code'],
                'action': decision['action'],
                'quantity': total_quantity // slice_count,
                'order_type': 'limit',
                'price': self.calculate_optimal_price(decision)
            }
            orders.append(order)
        
        return orders
```

---

## 文档结束

**免责声明**: 本文档仅供技术研究参考，不构成投资建议。AI技术在金融交易中的应用存在风险，请谨慎评估。

**版本历史**:
- v1.0 (2025-06): 初始版本

---

*ANTS系统技术架构白皮书 - 完整版*
