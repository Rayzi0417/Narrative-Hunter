# Project Manifesto: A-Share Narrative Intelligence System (基于第一性原理)

## 1. Core Philosophy (核心信仰)
我们构建的不是普通的量化系统，而是基于 **罗伯特·席勒《叙事经济学》** 与 **欧奈尔《笑傲股市》** 的融合体系。
- **First Principle (第一性原理):** 股价 = 叙事强度 (Logic/Story) × 资金共识 (Liquidity/Volume)。
- **Goal:** 利用 AI 捕捉"叙事爆发期" (SIR Model: R0 > 1)，并结合"技术面结构" (VCP/Trend) 进行交易。

## 2. Hardware Context (硬件环境)
- **GPU:** NVIDIA RTX 4090 D (24GB VRAM) - **必须强制使用本地 CUDA 加速向量计算**。
- **Storage:** 1.5TB SSD - 数据存储无瓶颈。
- **API:** Tushare (Data), Doubao/Volcengine (Intelligence).

## 3. System Architecture (系统全景图)
系统分为四个独立但协作的模块 (Agents)：

### Module A: The Hunter (数据采集与发现) - *Current Status: MVP Done*
- **Input:** Tushare News, AkShare, RSS (Future).
- **Core:** BGE-M3 Embeddings + BERTopic Clustering.
- **Output:** 每日叙事热点列表 (Topics)。

### Module B: The Mapper (标的映射) - *Next Step*
- **Role:** 将抽象的"叙事话题" (如：商业航天) 映射到具体的"A股代码" (如：中科星图)。
- **Logic:** 关键词匹配 + 产业链知识库 + 概念板块关联。

### Module C: The Quant (技术验证) - *Future*
- **Role:** 欧奈尔/米勒维尼技术过滤器。
- **Logic:** 检查 Module B 选出的股票，是否处于 VCP 结构、是否有口袋支点、RPS 强度是否 > 80。

### Module D: The Trader (交易执行) - *Future*
- **Role:** 风险控制与下单。
- **Logic:** 凯利公式仓位管理 + QMT 接口执行。

## 4. Current Progress
- MVP 已完成：能从 AKShare 获取新闻，利用 4090 本地聚类，并调用豆包生成 SIR 分析报告。

## 5. Coding Rules
- 所有耗时的计算（向量化、聚类）必须在本地 GPU 上运行。
- 所有逻辑推理调用 LLM API。
- 代码必须模块化，便于后续扩展。

---

## 6. API Credentials (敏感信息 - 请勿泄露)
```
TUSHARE_TOKEN = "5ad22032fe76d18a463766742275d07b399fe5b7988a2420891fa045"
DOUBAO_API_KEY = "96151b42-e4f2-4935-b3c9-8c06d7c142e1"
DOUBAO_BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"
DOUBAO_MODEL_ID = "ep-m-20260116162600-qkpxj"
```

## 7. File Structure (项目结构)
```
D:\Narrative_Hunter\
├── PROJECT_MANIFESTO.md    # 项目宣言（本文件）
├── main.py                 # 主程序入口
├── demo.py                 # MVP 演示脚本
├── requirements.txt        # 依赖列表
└── (future modules...)
    ├── module_a_hunter/    # 数据采集与发现
    ├── module_b_mapper/    # 标的映射
    ├── module_c_quant/     # 技术验证
    └── module_d_trader/    # 交易执行
```

## 8. Quick Start
```bash
# 1. 安装依赖
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121
pip install sentence-transformers bertopic akshare openai pandas

# 2. 运行叙事发现
python main.py
```

## 9. Next Steps (下一步计划)
1. **Module B 开发**：将叙事话题映射到 A 股标的
2. **概念板块数据**：接入 Tushare/AKShare 概念板块接口
3. **产业链知识库**：构建叙事→行业→个股的映射关系
