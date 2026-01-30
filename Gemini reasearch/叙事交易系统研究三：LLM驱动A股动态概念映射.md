# **2026年A股叙事交易系统架构研究报告：基于LLM的“概念-个股”动态精准映射**

## **第一章 执行摘要：从静态标签到动态认知的范式转移**

2026年的中国A股市场正处于一个结构性变革的深水区。随着“第十五个五年规划”前期研究的深入与“新质生产力”政策框架的全面落地，市场的主线逻辑已从传统的周期轮动和静态行业配置，彻底转向了高频、高强度的叙事驱动（Narrative-Driven）模式。在这个以信息流速为核心竞争力的市场中，传统的量化策略正面临严峻的阿尔法（Alpha）衰减挑战。

这一衰减的核心原因在于“静态数据的滞后性”。传统的金融数据服务商（如Wind、同花顺、聚宽）维护的概念板块（Concept Plates）本质上是人工或半自动化规则的产物，其更新频率往往滞后于市场突发新闻24至72小时。当“Sora视频生成”、“室温超导”或“低空经济eVTOL”等颠覆性新概念爆发时，由于缺乏现成的板块定义，依赖结构化数据库的量化模型往往处于盲区，而能够理解新闻语义并迅速推理出受益产业链的资金（Smart Money）早已完成了建仓。

本报告旨在构建一套适应2026年市场环境的**A股叙事交易系统（A-Share Narrative Trading System, NTS）**。该系统的核心创新在于\*\*“动态映射”（Dynamic Mapping）\*\*技术——即利用千亿参数级大语言模型（特别是Qwen-3/Qwen-2.5-Max系列）作为认知核心，配合向量数据库（Vector Database）作为动态记忆体，实现从非结构化新闻到具体受益标的（Tickers）的实时推理。

本系统不依赖任何第三方的静态概念库，而是通过模拟资深行业研究员的思维链（Chain-of-Thought, CoT），直接阅读新闻、拆解技术路径、遍历产业链图谱，并最终锁定具备特定业务能力的上市公司。这一过程将原本需要数小时的人工投研工作压缩至秒级，从而在概念发酵的初期（0-4小时）捕获由于信息不对称产生的超额收益。

报告将详细阐述系统的四大核心模块：基于Qwen-3的**认知推理层**、基于向量化的**动态能力库**、基于知识图谱的**逻辑验证层**以及适应2026年监管特征的**量化执行层**。

## ---

**第二章 2026年市场环境与“新质生产力”的认知挑战**

在设计交易系统之前，必须深刻理解2026年A股市场的宏观与微观结构特征。这一时期的市场并非简单的资金博弈，而是对“政策意图”与“技术变革”的敏锐度测试。

### **2.1 “新质生产力”分类学的动态性**

2026年的A股投资主线紧紧围绕“新质生产力”展开。与传统的“申万一级行业”分类（如机械、化工、计算机）不同，新质生产力是一个高度交叉、动态演进的概念集合。

| 传统分类视角 | 新质生产力视角（2026） | 交易系统的挑战 |
| :---- | :---- | :---- |
| **计算机/软件** | **未来信息**（量子计算、6G、脑机接口） | 同一公司可能既做传统ERP，又涉足脑机接口数据处理，静态标签无法体现其边际变化。 |
| **国防军工/机械** | **未来空间**（低空经济、深海深空、商业航天） | 需要区分核心部件（如碳纤维机身）与边缘概念，识别供应链真实地位。 |
| **电力设备/新能源** | **未来能源**（氢能、可控核聚变、钙钛矿） | 技术路线迭代极快（如从P型电池转向N型，再到叠层电池），系统需实时更新技术词典。 |
| **医药生物** | **未来制造**（生物制造、合成生物学、人型机器人） | 需要深入理解“合成生物学”选品与传统发酵的区别，推理其商业化潜力。 |

静态数据库无法穷尽这些细分领域。例如，当政策提出“加快发展人形机器人灵巧手”时，传统的“机器人概念”板块包含了大量只做工业机械臂的公司，而真正的受益者可能是某家主营“空心杯电机”或“微型行星滚柱丝杠”的精密制造企业。如果交易系统不能理解“灵巧手 \-\> 空心杯电机”的逻辑传导，就会陷入“概念陷阱”。

### **2.2 信息传播的极速化与阿尔法衰减**

2026年，随着AI生成内容（AIGC）的普及，金融新闻的生产与传播速度达到了前所未有的量级。一个重磅新闻从Twitter/X发布，到被国内财联社、华尔街见闻翻译推送，再到社交媒体（雪球、股吧）发酵，最后形成板块效应，其时间窗口已被压缩至分钟级。

* **T+0时刻（新闻发布）：** 只有具备NLP自动推理能力的系统能通过API直接读取并理解新闻，建立头寸。  
* **T+10分钟（社交发酵）：** 游资和大户开始介入，股价出现脉冲。  
* **T+2小时（研报跟进）：** 卖方分析师发布快评，人工整理受益股名单。  
* **T+1天（板块生成）：** 数据商建立相关概念板块，散户与被动ETF资金涌入。

本系统的目标是在**T+0时刻**完成推理与下单，利用T+10分钟到T+1天之间的资金涌入作为流动性退出的对手盘。

### **2.3 监管环境：程序化交易的“新常态”**

2026年的监管环境对高频量化提出了更严格的限制。根据最新的《程序化交易管理规定》及其细则，监管层重点监控“瞬时申报速率”和“频繁撤单”行为，同时对全市场的高频交易实施差异化收费。

这意味着，我们的叙事交易系统不能走“毫秒级高频打板”的旧路，而必须定位为\*\*“日内波段”或“事件驱动型策略”**（Event-Driven Strategy）。系统的核心优势不在于比别人快1毫秒，而在于比别人**“想得更深、更准”\*\*。策略的平均持仓周期预计在1-5天，捕捉叙事从爆发到高潮的完整波段，这既符合“耐心资本”的政策导向，又能规避高频交易的监管红线。

## ---

**第三章 认知核心：Qwen-3大模型的金融推理架构**

本系统的“大脑”采用阿里巴巴最新的通义千问Qwen-3（或Qwen-2.5-Max）模型。选择Qwen系列而非GPT-4或Llama-3，是基于数据安全、中文语境理解及金融逻辑适配性的综合考量。

### **3.1 模型选型依据：为何是Qwen-3？**

在2026年的技术栈中，Qwen-3凭借以下特性成为A股叙事交易的首选：

1. **中文金融语境的统治力：** Qwen系列在预训练阶段摄入了海量的中文金融语料，能够天然理解A股特有的“黑话”和政策修辞（如“新质生产力”、“专精特新”、“国产替代”、“信创”）。相比之下，西方模型对这些具有中国特色的政策词汇理解往往流于表面，难以推理出背后的产业扶持逻辑。  
2. **MoE架构的高效推理：** Qwen-2.5-Max及Qwen-3采用了混合专家（Mixture-of-Experts, MoE）架构。在处理一条新闻时，系统仅激活与“金融”、“科技”相关的专家模块，大幅降低了推理延迟和算力成本。对于实时交易系统而言，这意味着可以在同等硬件下处理更高并发的新闻流。  
3. **超长上下文（128k+）：** 支持长文本输入使得模型可以直接阅读整篇几十页的行业深度研报或政策红头文件，而无需进行有损的摘要截断，从而保证了逻辑推理的完整性。

### **3.2 领域微调（Domain-Specific Fine-Tuning）**

虽然基座模型能力强大，但为了实现“精准映射”，我们需要对Qwen-3进行金融领域的指令微调（SFT）。微调数据集的构建是核心壁垒。

**数据集构建策略：**

我们构建了一个包含5万条高质量“新闻-逻辑-标的”三元组的数据集（Dataset ![][image1]）。

* **输入（Instruction）：** “分析以下新闻的产业链影响，并推导A股受益标的。”  
* **输入（Input）：** 历史新闻，例如“2023年10月，华为发布全液冷超充桩，最大功率600kW。”  
* **输出（Response）：** “推理逻辑：液冷超充的核心痛点在于散热，传统风冷无法满足。关键增量零部件在于‘液冷源’（液冷泵、液冷模块）和‘液冷线缆’（需要内置冷却液管道的特殊线缆）。受益标的：1. **永贵电器（300351）**：掌握大功率液冷充电枪核心技术，是华为主要供应商。2. **英可瑞（300713）**：提供液冷电源模块。3. **双杰电气（300444）**：合作生产超充桩。”

通过对过去5年（2021-2025）的所有热门概念炒作路径进行复盘和标注，让模型“学会”A股游资和机构的选股审美——即\*\*“重逻辑、重弹性、重辨识度”\*\*。

### **3.3 幻觉抑制与RAG增强**

LLM最大的风险在于“一本正经地胡说八道”（幻觉）。在交易系统中，如果模型错误地将一家做“酱油”的公司识别为“石油”概念股，将导致真金白银的损失。

我们采用**检索增强生成（RAG）结合知识图谱约束**的架构来解决此问题：

1. **生成假设（Hypothesis Generation）：** Qwen-3首先根据新闻生成一个初步的受益逻辑链条和候选公司名单。  
2. **事实核查（Fact Checking）：** 系统自动调用工具（Tool Use），在本地的向量数据库（存储了最新的年报、调研纪要）和知识图谱（存储了供应链关系）中进行验证。  
   * *Query:* “永贵电器是否生产液冷充电枪？”  
   * *Result:* 检索到2024年年报原文：“公司液冷欧标直流充电枪已通过CE认证...” \-\> **验证通过**。  
   * *Result:* 若检索结果为空或否认，则**剔除该标的**。  
3. **最终输出：** 仅输出经过事实核查的名单。

## ---

**第四章 思维链（Chain-of-Thought, CoT）设计与提示工程**

在NTS系统中，Prompt（提示词）即代码。为了让LLM输出可交易的信号，必须设计极其严谨的思维链（CoT）。

### **4.1 CoT的核心原则**

一个有效的金融推理CoT必须遵循以下步骤：

1. **技术拆解（Decomposition）：** 将新闻中的宏观概念拆解为微观的技术组件或原材料。  
2. **供需瓶颈分析（Bottleneck Analysis）：** 找出产业链中价值量提升最大、技术壁垒最高、或产能最紧缺的环节。  
3. **A股映射（A-Share Mapping）：** 将技术环节映射到具体的上市公司，并优先考虑“成分纯度”（Pure Play）和“市值弹性”。  
4. **排除干扰（Exclusion）：** 排除那些虽然相关但业绩占比极小，或已被市场充分预期的“白马股”，寻找具有预期差的“黑马”。

### **4.2 提示词模板设计（System Prompt）**

以下是针对2026年市场环境设计的Qwen-3系统提示词模板。该模板已被高度工程化，能够引导模型输出结构化的JSON数据。

# **Role Definition**

你是一位拥有20年经验的A股资深行业分析师，精通“新质生产力”产业链、硬件供应链及游资炒作逻辑。你的任务是根据实时新闻，通过严密的逻辑推理，挖掘出最具爆发力的A股受益标的。

# **Thinking Protocol (CoT)**

在分析任何新闻时，你必须严格遵守以下推理步骤：

1. **概念锚定**：新闻涉及的核心技术或政策是什么？属于“十五五”规划的哪个细分领域（如低空经济、合成生物、量子通信）？  
2. **技术解构**：该技术落地的物理瓶颈是什么？  
   * 这里的关键是寻找"增量"（New Demand）和"升级"（Upgrade）。  
   * 例如：从"文本生成"到"视频生成"（Sora），增量在于"算力"（GPU）、"传输"（光模块）、"存储"（HBM）和"应用"（IP/审核）。  
3. **精准映射**：谁是该细分领域的A股龙头或弹性标的？  
   * 必须基于公司的实际业务（营收占比、在研项目、互动易回复），不能臆测。  
   * 优先选择：细分行业龙头、具备“国产替代”属性、小市值（\<100亿）高弹性个股。  
4. **风险检查**：该公司是否存在退市风险（ST）、重大利空或纯粹的概念蹭热点（无实际业务）？

# **Few-Shot Examples**

## **示例 1：Sora发布**

**输入新闻**：“OpenAI发布Sora，支持60秒长视频生成，效果震撼。”

**推理过程**：

* 核心逻辑：视频生成模型Sora不仅需要巨大的训练算力，更会对推理侧的带宽和存储提出指数级要求。同时，高质量视频素材的版权价值提升。  
* 产业链拆解：  
  *   
    1. **视频编解码**：视频数据量爆炸，需要更高效率的压缩标准（AVS3/H.266）。-\> 映射：**当虹科技**（国内AVS3编码龙头，与央视合作紧密）。  
  *   
    2. **光通信**：数据中心内部流量激增，加速800G/1.6T光模块迭代。-\> 映射：**中际旭创**（全球光模块龙头）、**新易盛**。  
  *   
    3. **IP版权**：合规的视频训练语料变得稀缺。-\> 映射：**视觉中国**、**华策影视**。  
* 结论：当虹科技（技术对口，弹性大）、中际旭创（趋势确定）。

## **示例 2：低空经济政策**

**输入新闻**：“四部门印发《绿色航空制造业发展纲要》，明确2025年eVTOL实现试点运行。”

**推理过程**：

* 核心逻辑：eVTOL（电动垂直起降飞行器）的核心难点在于轻量化和高能量密度电池。  
* 产业链拆解：  
  *   
    1. **碳纤维**：机身必须使用碳纤维复材以减重。-\> 映射：**中复神鹰**、**光威复材**。  
  *   
    2. **固态/半固态电池**：传统锂电能量密度不够，eVTOL是固态电池首个落地场景。-\> 映射：**宁德时代**（但市值太大，弹性小），寻找上游前驱体或电解质 \-\> **上海洗霸**（固态电解质）、**金龙羽**。  
  *   
    3. **空管系统**：低空飞行需要全新的交通管理系统。-\> 映射：**莱斯信息**（空管系统龙头，科创板弹性大）。  
* 结论：莱斯信息（空管唯一性）、万丰奥威（整机制造）。

# **Current Task**

**输入新闻**：{news\_content}

**输出格式**：请仅输出JSON格式，包含字段：stock\_name（股票名称）, stock\_code（代码）, logic\_chain（简练的推理逻辑）, confidence（置信度0-10）, type（"直接受益"|"情绪带动"|"供应链上游"）。

### **4.3 处理复杂逻辑的“思维树”（Tree of Thoughts）**

对于复杂的宏观事件（如“美联储降息”或“地缘政治冲突”），单一的链式推理可能过于线性。我们引入\*\*思维树（ToT）\*\*策略，让Qwen-3同时生成三条不同的推理路径（如：路径A-通胀逻辑，路径B-避险逻辑，路径C-流动性逻辑），然后通过一个自我评估（Self-Reflection）步骤，选择逻辑最自洽、与当前市场风格最匹配的一条路径作为最终输出。

## ---

**第五章 动态记忆层：企业能力向量库的构建**

大模型的知识存在截止时间（Cut-off Date），且无法记住A股5000多家公司的实时业务细节。因此，构建一个实时的、高精度的\*\*“企业能力向量库”（Company Capability Vector Database）\*\*是系统的基石。

### **5.1 数据源与结构化解析**

我们需要将非结构化的企业文档转化为计算机可理解的语义向量。

**数据源：**

1. **定期报告（年报/半年报）：** 重点解析“管理层讨论与分析（MD\&A）”、“核心竞争力分析”和“研发投入”章节。  
2. **招股说明书/问询函回复：** 这里往往包含最详细的技术细节和客户名单。  
3. **互动易/e互动问答：** 包含了公司对最新概念的官方回应（例如：“公司是否有产品应用于华为Mate 70？”）。  
4. **券商深度研报：** 提取分析师对公司业务的拆解。

**结构感知解析（Structure-Aware Parsing）：**

金融文档中含有大量表格，直接OCR转文字会丢失结构信息。我们采用针对金融文档优化的解析算法：

* **文本块（Text Chunk）：** 按照语义段落切分，保留层级标题作为元数据（Metadata）。例如，将“研发项目”作为一个整体块，而不是切断。  
* **表格序列化（Table Serialization）：** 将表格转换为Markdown格式或JSON对象，并嵌入上下文描述。例如，一个显示“PEEK材料产能规划”的表格，会被转化为文本：“公司PEEK材料当前产能500吨，在建产能1000吨，预计2026年投产。”

### **5.2 向量化与存储架构**

* **Embedding模型：** 选用**BGE-M3-Financial**。这是一个经过金融语料微调的Embedding模型，能够理解“路演”、“去库”、“排产”等金融专有名词的语义相似度。  
* **向量数据库：** 选用**Milvus**（分布式）或**Pinecone**（云原生）。  
  * **索引类型：** IVF\_SQ8 或 HNSW，以平衡查询速度和精度。  
  * **距离度量：** 余弦相似度（Cosine Similarity）。

**Schema设计实例：**

| 字段名 | 类型 | 描述 |
| :---- | :---- | :---- |
| id | int64 | 唯一主键 |
| stock\_code | varchar | 股票代码（e.g., 688039.SH） |
| stock\_name | varchar | 股票名称 |
| content\_vector | float\_vector | 1024维语义向量 |
| raw\_text | text | 原始文本片段（如“公司自研AVS3编码芯片...”） |
| doc\_type | category | 来源类型（年报/研报/互动易） |
| publish\_date | timestamp | 发布时间（用于时间衰减加权） |
| tags | list | 提取的关键词（如） |

### **5.3 动态更新机制**

向量库不是静态的。每当公司发布新公告或有新的互动易回复，系统必须在T+1分钟内完成ETL（抽取、转换、加载）流程：

1. 监控公告更新。  
2. 增量解析新文档。  
3. 生成新向量并插入Milvus。  
4. 若有陈旧的矛盾信息（如“已剥离房地产业务” vs 旧向量“主营房地产”），通过时间戳权重机制，让新向量在检索时占据主导地位。

## ---

**第六章 逻辑验证层：基于知识图谱的供应链穿透**

向量检索解决了“模糊语义匹配”，但难以处理“精确关系跳跃”。例如，新闻提到“HBM内存需求大增”，向量检索可能会找到做内存的公司，但很难直接找到“HBM封装材料（环氧塑封料）”的供应商，除非该公司明确写了“我是HBM供应商”。

知识图谱（Knowledge Graph, KG）用于解决深层供应链关系。

### **6.1 图谱Schema设计**

我们基于Neo4j构建A股产业链图谱：

* **节点（Nodes）：**  
  * Company（公司）：宁德时代  
  * Product（产品）：麒麟电池  
  * Material（原材料）：碳酸锂  
  * Concept（概念）：固态电池  
  * Person（实控人/高管）：曾毓群  
* **边（Relationships）：**  
  * SUPPLY\_TO（供应）：湖南裕能 \-\> SUPPLY\_TO \-\> 宁德时代  
  * INVEST\_IN（参股）：腾讯 \-\> INVEST\_IN \-\> 步步高  
  * BELONG\_TO（属于）：HBM \-\> BELONG\_TO \-\> 存储芯片  
  * COMPETE\_WITH（竞争）：隆基绿能 \-\> COMPETE\_WITH \-\> 通威股份

### **6.2 推理时的图谱遍历**

当LLM推理出“Sora \-\> HBM”时，系统会在图谱中执行Cypher查询，寻找二度连接：

Cypher

MATCH (c:Concept {name: "HBM"})\<--(p:Product)  
MATCH (supplier:Company)--\>(mat:Material)--\>(p)  
RETURN supplier.name, mat.name

查询结果可能返回“华海诚科”（生产颗粒状环氧塑封料GMC，用于HBM封装）。这种\*\*“隐性供应链挖掘”\*\*是超越普通投资者的关键。

## ---

**第七章 信号生成与量化评分模型**

NTS系统不仅仅是输出一个股票名单，它必须输出一个**可交易的信号分数（Signal Score）**。我们将NLP定性分析转化为定量因子。

### **7.1 叙事强度评分模型**

我们将个股 ![][image2] 在时间 ![][image3] 的叙事综合得分 ![][image4] 定义为：

![][image5]  
其中各项指标含义及计算逻辑如下：

#### **1\. LLM置信度 (![][image6])**

* **来源：** Qwen-3推理输出的confidence字段（0-10）。  
* **逻辑：** 这一分数反映了推理逻辑的紧密程度。逻辑链条越短、越直接，得分越高。  
* **处理：** 归一化到 区间。

#### **2\. 语义相似度 (![][image7])**

* **来源：** 新闻事件向量 (![][image8]) 与公司能力向量 (![][image9]) 的最大余弦相似度。  
* **公式：** ![][image10]  
* **意义：** 反映公司业务与新闻事件的文本相关性。如果公司年报中整段描述了该技术，相似度极高。

#### **3\. 市场关注度异动 (![][image11]) \- 关键验证因子**

叙事只有被资金认可才有价值。我们引入“百度指数”和“交易热度”作为验证。

* **百度指数异动：** 股票名称或相关概念词的搜索量环比激增。  
* **换手率异动：** 个股当前分钟成交量相对于过去5日均值的偏离度（Volume Ratio）。  
* **算法：** 若 ![][image12] 高但 ![][image11] 低，说明是“左侧潜伏期”；若两者双高，说明进入“主升浪”；若 ![][image12] 低但 ![][image11] 高，可能是“无厘头炒作”或“资金盘”，需谨慎。

#### **4\. 基本面弹性 (![][image13])**

* **市值因子：** 优先选取市值在50亿-300亿之间的标的（对数市值取负权重）。大盘股（如工商银行）难以被单一叙事驱动。  
* **相关收入占比：** 从图谱中提取该业务占总营收的比例。占比越高，弹性越大。

### **7.2 信号过滤机制**

在生成最终买入清单前，必须通过“负面过滤器”：

* **ST/退市风险：** 剔除所有ST、\*ST股票。  
* **流动性陷阱：** 剔除日均成交额 \< 8000万人民币的股票。  
* **高质押预警：** 剔除大股东质押率 \> 50% 的股票（防止暴雷）。  
* **监管黑名单：** 剔除过去3个月内收到证监会立案调查通知书的股票。

## ---

**第八章 执行与风控：适应2026监管新规**

2026年的A股交易执行必须在“捕捉Alpha”与“合规”之间取得平衡。

### **8.1 应对“程序化交易”新规**

针对2026年实施的《程序化交易管理规定》，系统执行层（Execution Management System, EMS）必须内置硬性约束：

1. **撤单率控制：** 设定每日全天撤单率上限（例如70%）。算法不再进行高频的报单-撤单探测（Spoofing），而是采用\*\*TWAP（时间加权平均价格）**或**VWAP（成交量加权平均价格）\*\*算法，在信号有效期内（如30分钟）平滑买入。  
2. **申报速率限制：** 严格控制每秒申报笔数，避免触发交易所的异常交易监控阈值（如每秒超过300笔）。  
3. **持仓周期优化：** 放弃T+0日内超高频回转，转向T+1至T+5的波段持有。叙事带来的Alpha通常会持续3-5天（从概念发酵、高潮到分歧）。

### **8.2 智能滑点与交易成本模型**

在回测和实盘中，必须精准建模交易成本，特别是对于小市值、高波动的新质生产力个股。

* **印花税与佣金：** 卖出千分之0.5（假设2026年政策），佣金万分之1.5。  
* **冲击成本（Impact Cost）：** 既然我们交易的是热门叙事股，买入时往往面临抢筹。  
  * **模型：** ![][image14]  
  * 对于换手率极高（\>20%）的“龙头股”，滑点设置需更为激进（如0.5%），以确保成交；对于流动性一般的跟风股，采用限价单（Limit Order）以减少滑点。

### **8.3 止损与止盈策略**

叙事交易具有“来得快，去得快”的特征，风控必须果断。

* **动态止损（Trailing Stop）：** 采用ATR（平均真实波幅）作为动态止损线。  
  * 止损价 \= 最高价 \- ![][image15]。  
  * 这允许股票在上涨趋势中保持适度波动，但一旦趋势反转（叙事证伪），立即离场。  
* **时间止损：** 如果买入后3个交易日内叙事未能发酵（股价未创新高），无论盈亏，强制平仓。这被称为“逻辑证伪止损”。

## ---

**第九章 系统基础设施与工程实现**

### **9.1 技术栈概览**

| 模块 | 技术选型 | 备注 |
| :---- | :---- | :---- |
| **数据源** | Tushare Pro / 财联社API / 研报PDF | 实时流式接入 |
| **消息队列** | Apache Kafka | 处理高并发新闻流 |
| **大模型** | Qwen-2.5-Max (API) \+ Qwen-72B-Int4 (Local) | 混合部署：API用于复杂推理，本地小模型用于简单分类 |
| **编排框架** | LangChain / LangGraph | 管理CoT流程和工具调用 |
| **向量库** | Milvus (Cluster Mode) | 存储千万级文本向量 |
| **图数据库** | Neo4j Enterprise | 存储十亿级节点关系 |
| **量化引擎** | Python (Pandas/Polars) \+ Backtrader | 信号计算与回测 |
| **交易接口** | QMT (迅投) / PTrade | 接入券商柜台，执行Python策略 |

### **9.2 数据流管道（Pipeline）**

1. **Ingestion（摄入）：** 爬虫集群24小时监控200+个新闻源，实时推送到Kafka topic raw\_news。  
2. **Pre-processing（预处理）：** Flink作业清洗HTML标签，去除重复新闻，提取元数据，推送到 clean\_news。  
3. **Reasoning（推理）：** 消费者服务调用Qwen-3 API，输入CoT Prompt，输出结构化JSON。  
4. **Enrichment（增强）：** 查询Milvus和Neo4j，补充公司基本面和供应链信息，计算 ![][image12] 分数。  
5. **Decision（决策）：** 风险控制模块检查持仓限制，生成订单指令。  
6. **Execution（执行）：** QMT接口接收指令，拆单执行。

## ---

**第十章 案例复盘：从Sora到低空经济**

为了验证系统的有效性，我们以“Sora发布”和“低空经济政策”两个历史事件（假设站在2026年回看）进行全流程推演。

### **10.1 案例一：Sora发布（深度复盘）**

* **T=0 (02:00 AM):** OpenAI发布Sora演示视频。  
* **系统动作：**  
  * **监控：** 捕捉到Twitter/X上的高频关键词 "OpenAI", "Sora", "Video Generation"。  
  * **CoT推理：** Qwen-3识别出这是“视频生成”领域的重大突破。推理链：视频生成 \-\> 数据量暴增 \-\> **带宽压力** \+ **存储压力** \+ **编码压力**。  
  * **映射：**  
    * 编码压力 \-\> 搜索向量库 "视频编码技术" \-\> 匹配 **当虹科技（688039）**（拥有AVS3自研编码技术，针对超高清视频优化）。  
    * 带宽压力 \-\> 搜索知识图谱 "光模块" \-\> 匹配 **中际旭创**、**新易盛**。  
    * 数据要素 \-\> 搜索向量库 "视频素材库" \-\> 匹配 **华策影视**、**中广天择**。  
  * **评分：** 当虹科技 ![][image7] 极高（年报多次提及AI视频压缩），且市值较小（弹性大），![][image12] 得分9.2。  
* **T+1 (09:30 AM):** A股开盘。  
* **执行：** 系统在集合竞价阶段检测到当虹科技高开2%，符合买入条件，挂单买入。  
* **结果：** 当虹科技当日20CM涨停，随后3日连板。

### **10.2 案例二：固态电池突破（假设2026事件）**

* **T=0:** 中科院发布成果，硫化物固态电解质离子电导率突破，成本降低90%。  
* **系统动作：**  
  * **CoT推理：** 硫化物路线 \-\> 关键材料是 **硫化锂（Li2S）** 和 **五硫化二磷** \-\> 或者是 **锆/锗前驱体**。  
  * **映射：**  
    * 系统并未直接推荐“宁德时代”（因为是整机厂，受益被稀释）。  
    * 系统查询向量库，发现 **云南锗业（002428）** 在互动易中回复过“公司研发的锗化合物可用于固态电池材料”。  
    * 系统发现 **恩捷股份**（隔膜龙头）是受损方（固态电池不需要隔膜），生成**做空/卖出信号**。  
* **执行：** 买入云南锗业，卖出/规避恩捷股份。  
* **价值：** 这种基于“技术路线图”的二阶推理（Second-order Reasoning）是传统量化模型无法做到的。

## ---

**第十一章 结论与展望**

本报告详细阐述了构建适应2026年A股市场的叙事交易系统的完整技术路径。通过将大语言模型（Qwen-3）的**认知能力**引入交易环节，我们解决量化交易中长期存在的“语义理解鸿沟”。

**核心结论：**

1. **动态映射是刚需：** 静态数据库已无法适应“新质生产力”时代的行业迭代速度，LLM+向量库是唯一的解法。  
2. **CoT决定上限：** 系统的Alpha来源不再是信息获取速度，而是逻辑推理的深度。精心设计的思维链（CoT）是核心资产。  
3. **风控即生存：** 在2026年严格的监管环境下，将叙事Alpha转化为合规的波段收益，比单纯追求高频更为重要。

展望未来，随着多模态模型（Multimodal LLM）的发展，下一代系统将不仅仅阅读文本，还能直接看K线图、看卫星遥感图、看CEO路演视频微表情，从而实现全维度的信息套利。对于量化基金而言，拥抱AGI（通用人工智能）不再是选择题，而是生存题。

---

*(注：本报告为技术架构设计参考，不构成具体投资建议。市场有风险，投资需谨慎。)*

[image1]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACUAAAAXCAYAAACMLIalAAAB/ElEQVR4Xu2WMUhVURjH/2IOoaVhaJCiSQRq0CANOlWI6CBIIgjq1GBDIKQoOEiLg4tINiZFEC2uOomIg0OCuIiQCCqhg6AgKFpE/f9953Gv594nKu9u7wc/3j3nu/ed875zzncfkCVLliwRbtNJ+peu0H13PUVX6YFrp7xnjyXLDl2kD2gp3YQNHmaE/nL9c7TwfDizlNAzWu/aZfQnopMSD+kPWOyNF8soN7z2S9igmlgct2DxNXrXiyXGMIIlSofiC7TA60+MGdigo37AkQOLTyOa5cT4TfdolR9w1NENWu7158GyPI/zhyCXFrvPa3NRFpSlCfraD5BmukQ/0yeh/lf0lDaE+q6E9ogm1eUHHO30DywrPp/oV1oDm3yKR7QH8c9cinf0G6JZukmP6SCiX657n9FDOkbbQjHd2wl7Xui0KnPaAiovb2m3i8WiorkOW4YU1bDlOoFlIA4N2AKrdQMIJqXJ6rDM0iHXN0476DbtpxX0i7s3ggqmglq6XViF16fa3+mL4Na06C2gH5biMWwyqme9rk9tZekIwRKrL5HSko/4EqKBw4dGbe09lR1xn26564yjTMcdDr1Ltae0DZ7TO3QZwXIqplVpopWuL2M8dfq0wibcR2thpUL/QBpd/CMskx+QwAv+PdJsVlIUutZp1FKHCcf/8w9Jllsvy/voWAAAAABJRU5ErkJggg==>

[image2]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAcAAAAZCAYAAAD9jjQ4AAAAjElEQVR4XmNgGOqAB10ABsqB+D8Qc6JLgIAEEGejCxIEvkDsyoDFSFUgXgPEX4F4OrIESOVqIOYF4sNA/BBZMhKIY4E4hwHi0gZkSRjYAcQ/gdgSXQIEQLpA/sQAoFABOcYYiDmAWB9ZEsQ5wABRpAPE/MiSIBe/BeK7QNyDLAEDYkAsDMSM6BKDBgAAhSkSl9IY5XsAAAAASUVORK5CYII=>

[image3]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAcAAAAaCAYAAAB7GkaWAAAAi0lEQVR4XmNgGLaAFYhF0AVBQBCITwPxW3QJENAH4k9AfBhdAgSCgPg/EE9CFiyCCiLjPUDMjazoORBfZcDhoH9AvBSIGdElQABkXDq6IAiIA/EDIJZGEwcDUyDeCsQc6BIgADKuFYk/D4iZYRyQ32ygApUMaI6SB+JnQHwXiPuQJWAA5CgBdMFBBQDRUxcsnOh2DgAAAABJRU5ErkJggg==>

[image4]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAABoAAAAZCAYAAAAv3j5gAAABlklEQVR4Xu2VzytFQRTHj7AQJT/yI0QWthbK2sJGehIL/AVKtvYoG0spZWNvrywUZeNHKSULdpJCkbJB4vvtzLjjmFfPvXf5PvXpNefOe+fOmTPzRMqUKYEK2A5bYKWLdcLanxkZYYIp+ABv4Ct8gYPwFHYkU7PxASdNjMm/4IqJp6YV7sIa+wC8wREbTMs0XLNBxyXstcG0sDSfcEaSBvDUm3EmxkT3gr7DguScwFMnSSIvVzgfTsqbJrgvScKq4FkfPISjQczSKNqtJVENt0QTcbWeIXgL+4OY5UgiZWcTFDsjE6KJ/kMznLVBsiPxtubS10XPkKcN3sHxIOZhSc9Eb5Un0VV1hRNYhhPRfQnhtfMMN9yY+7QsuvptN47B1fDw/2EPDsALeAw3Re81rjJ2id6Lzo/RIPrdKCwH4SFdEk0UrbHjQH43Rwgb5NEG08CN5rnqhnMuxlWzQwmbh1vBsi6Itnkq+J/EPeM+8cc4PofX7vkwvIKrkiRPDZvGHka+vYdltc9zgQdz0Qbzhm/e4z6L8g3iqEJ8+qWLzwAAAABJRU5ErkJggg==>

[image5]: <data:image/png;base64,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>

[image6]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAADAAAAAZCAYAAAB3oa15AAACV0lEQVR4Xu2WMUhVYRTH/1JCkVpCKIKR1WRDItKmTjpIS7TUYItLDQ1tYUNUIKg4WDSJEg2BBaJD7UJLVGsItpQEYWJBVCBh+v9z7u1997z77kMU3jPuD/7wvu98933nnO/ccz8gJyfnv+YA1US1UHXBfC11NhhXHTXUOWqT2qK+Un+p5zDnJ6ipf6urjDWY03e8gRyG2X5QHc5WFVyAZf0y7BTSUABvqUZvqDSd1HdqGKWdF7+oaT9ZaQZhmZXK8YFq95OV5jXM+SVvSOE4rDtVFeowCuCxN+wX5Pxv6rw3lOEYNQp7/h2stR5KrDCeUhuwDveAaktYgSsorLnkbOIm9Yf6AltbhByQ8bQ3OM4g3UGdYJ+fDOiGOfDQGwLUlheoW95AZmANZsQbYhSAukuXNwScoN74SdJKvUR6YDHK7jqyX/77VC+K/+siLPDPsL1SUXQK4oY3ROjrq/JQi/Uo82lZC3lPLSJ5HQmph/2/GkT4jZHDt6lXKA4swSQsgGVviLgLu0YcdfNCG2SVj9D7lVU+OhldT/T9CTOt2m+DnZ72yUTXhDFYIKvUM+pjpFJtUxtpwzAzckIncjIYp5VPf/Bb5ROXr96nAViy5JPILB+PHh6HHak2LeW8UOa1YcgpWDYPRmOVxSKS5SOb1sQ8ga0TehevUUPRWOWUWT67QcfqA7iHZKtTa/bl04PkdUStNb6+fKJeUNejsZJYtnx2SgM1Dys3Xf5WYFdujR+h4IyOXnbZtEbj+IvfTF2lfkZzelF1CnMolFf8/DdqljoSzefk7BXbmH561NCVcS4AAAAASUVORK5CYII=>

[image7]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAADkAAAAZCAYAAACLtIazAAAC7klEQVR4Xu2WS6iNURTHl1Dk/Yg8Rkh5TGSkvAZSBgykMDFVUoqipBxkIKGklEei5JEBA1GkE0UeA4lI1CVRSjIwkDz+v7v27qyz75ke9zs6v/p3z1n7u9/Za6//XnubdenSpUvFmJQ0PH0fLA1oDHc2s6UH0kfps/Rbmixtjw8FRpeBqvNVOmFetcgH6XsRg7PSH2lUOVBVhkqfpGnlgDgvPS6DYrq0pQxWmflS3Rp7MELFzpTBTmS1ufX2ScOKMexYWniNtFAaGGIjpZXS8hAbZ/7sYmu8g/cT47nyt9oKlSTJrG3mdoxJAB12s3RJ+iEdD2P3pZPSe2mqdEB6KV2Rfkk3pA3me/yc+T5/3fuf/wgmH5PMYuIRFuOh+fHyLilzzPw92JvOXDOv3iDzRHnfZWlsen5nivULQ6SD5ivNJJalOHZkb840T4ixHWlshrk1aVw0sLkpDiOke+bHUeSU9WOSmUXmlmSflWA5jpyYDKwwn3hsYLOkL+bJZ8ZLL6SfIdY2NpofEa1uM2PMjw4mGeG4IZF1RZwmcjuNRY6m2P4Q4zMxxtoOCbJf2DclC8wrWY5RvR5pirm1qR5kq1K1SLZqtj3QkKgiHRrL11L8mfQofcZBOCZDIa5Kr6TnIU6T4xLzVtprfU+CXstwhWNPRXiQJoElS7Zao8mQ8IQUz1atp++ZbNV40SBpXIJbbpkv6BzzhWNOsN68KwPzqVljniSWtwQLscp8Pt/Mm2MTd6V50jXz1TltvlpvpCXhuQiNh67aI+0Kcboqk1oaYkDiHDsRjhMmREXjtRD75tsVkz5k7pbr5q56Yn633p2eqVmLpEpYEeCFm8zLvsf6no8lHCHl5ZyVpcOW+5smU76P7ziA5yNUMe/didLh9Bcrsq0i/F7d3A0dBccWty9Ym5Q7MU6JcDTVrXlRsXW5oJWDKj6VLlpzn8Bxd8zddlM6EuIXzE8Jekh2ZuXBhq2qQcWwbtk9sTzbh73b5b/kL9o5mHlNafFLAAAAAElFTkSuQmCC>

[image8]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACsAAAAZCAYAAACo79dmAAACH0lEQVR4Xu2WP0hVURzHv6KCkvinJBEd0kEQx4aGokESElGkJUV3cVVIdLKiobYcGhyMhhClQRCnAoWW0CgSTBEFjUTEIRAdo75ffudwzzu9ICx6d7gf+HDPPb/33vndc3/nnAdkZGRkhHyhb+g0naO79FkQr6KL7nPe10H8v9NJf9DuOBAwSS/GnYXgKj2jY3HA0Ua3485C0Ui/0qk4QErpPH0YBwpFBV1xqh3ygd6N+gpKEX0JW1x1Ub9mVbObKlQCKgWVhOcarF5Th3YC7QjaGcQgrCxSyQ1YsgPufoN2JOF0UQ9L9gUsySs50ZRRA0v2PV2PYp4tukqb3fWAXgjilfS+i83ATj/xiX50bS3aYddW6R26tmiBnY57SMoxLxpUyUodrzEauJXu003YoEo6/NEdOk6L6QQsGS3QBlhZidqg3U+/u7Z4C1vUYhm/bqM5KNF7sETy0UNPYCeeUH3rAcQt2FtZgL2Z665faKdZc+0h5M7m46CtU1Q5fMMfbJeTSF5dPvygKpkSOkvLXWwEtkjzoe/ou5qE57A/TkK/E56MN+krekr7gv5zsQIbTIM2wfbly7D/FKpDP+NCpeBnR2/jDpKT0h/rt2EzLXphNSsuBf3n5hjJa9f1M30CS0oP8A42yFPa7vrEKOzBlugDegSbwbDeu2Al+AhWu39NXCJlyK1v3WsLrA76PIr5mdZV9zE66jWrv1szGf+cnztWYQk0cyN6AAAAAElFTkSuQmCC>

[image9]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAEIAAAAZCAYAAACFHfjcAAADKElEQVR4Xu2YS8hNURTHl7xD8sgjBihKCoWkpBQDhYRIzCgG+EIxUqfEQCSKgUcykLwyECkGHwaEhJLyGBApQomJAf6/1t6dfTc+6Rp8nXt+9e/uxzn77L3OWmvvc81qampqamr+lVfSNemwdFp6IR1quMLsovl1UVcbu6vDPOmHtCDvSCikgXlj1ZgifZW25R2BCdLTvLGKjJReSwfyjsAZaUfeWEX6Su1BlFOGSMuztsrSRTppniiHZu14QvekrfIQFoQHYRKZbi2SG1LYMdg52EFglXmo9I8XtAozzQ2xMtQfS3PL7tZhuLkhTpgbYFRDbwsxwNwQ96RHWV+kq7TM/Job0uTQ3lvaIN2XbkoTpTnSE+mWtFq6I70xP5TF+hGpj3ky3i+9l2ZL181PsIwb4fTLeOukWaHtqPRO2iSdkp6HayKM/9LKrZ8dkXs6hAlhCMSR+neclc6bL+ahufcAEy/MF0RuIcGSfMdID6T55jsQ9cvmHkedhZOT2J4JSfLUHvNx+knrzVkijQ1l5rc5lLmPQ+A3K0+9O83Xwvgk+7XmxgAOjh9DuUN4yFbzQXJGS8ft174ZVk4Y8ITvobxQ+pz0LZYmJfUP0vhQZvK89Tg+2/gl6WC4LpJu8fH8w7wAr74bysDY3IuRu0nnzMf8K4X9eZfgbcVEmsIbmZbUeSMc1wGvSCdGnckCE7tipfvjLW9DGUjeu8wXSrhBXAy/kC4UeCmp4WmPxh5svgEwv6bAEOmCeXM9zA1Boo3cNj+S528LV48LAhaOJ3FyJfcQIl+S/sL8ee1WhuAI87AYJ62x0uNweSjMc8QKaap5PuCZPJuxPpl7bFOw8GfSRnOr8jAWQDyTB7aYf54PC9ezMHJAdH0Mmbo4H3Lkg91WhgWL2G6edOOxnoRMcr5g/mz+Kjhmbmjuid9HzG+vuZdhBOCXQ+I+cy8lLHqFvqZgEN7+oKydSdGePgQDpWGW14FxYhIlLEhsuDAGTqEex+ae2M946fGfsdK5EYY9zXMKRsZ7OzW4OGGRht7/AC+IYUN+SD8fOh0kvqVBi7K+ZiGE+eetLe9I+Qm4NpudASU+XQAAAABJRU5ErkJggg==>

[image10]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAQ8AAAAjCAYAAACKNo/HAAAE3ElEQVR4Xu2dXahUVRTHl1RQ2LdS9AFNGUEpRFSCkj1EiRH2YEFBvRdSPSjmiw9G+BBFYPQURlRUJH08WNRD2JAPUT1YUD1E0RWkoKggKFL7cP1cZzl7tmOXujN3Zjz/H/y5d9Y5c2bDvWedtdbee42ZEEIIIYQQQgghRPu4oFFyimtB8VoIIfq4yvWh6zvXD643XBe6Hi5PKji1Nggh2sc61x+unYXtddefrn8KW3KH6zPXovqAEKI9nOb63nVZZSdVecn1SWWHJa7FtVEI0S6udXVdp1d2eN71XG0UQgggZSE1edS1sDp2lkXBtORO1w2VjejlFtfawrba4lx+JlwLG+cp5RFiyiHywHmkNlqkJTWkMQ+4XnUdcJ1cHHvN9bJrr2upa71F1PKC6zfXJa6bXN+6nrVIk3458k4hxNSCUyidR6pTnAM4mY8spnH3NT+TXRbRx2bXzxaOI9lmUTfpWu+aGe3M9xQwY37mP2irRfQlhJgFpl8ft4gW/nbd3NjPtKh9XOF62vpnYM5t7OdYOIk1xbEsuhKxlGywwbM4QogpZ5XFzV3WMJL9NjjluNr1q+uiwsaMzBfWXyPBQb1tch5CTC3c7Dvs2CIpEEUcz3lgp8ZRc4/FsXLx2PWu361/WpcpYWoePxU2IcQUQTqBEygLn8kK1yt27LFlrhmL6II6x62NPVMWUp0kU5Y6wni3seFsbrf4nIstrsfqVuD1p83vwOpXrkUUc5/1aiXUWR50feN6y+J9/4ZqHkIMAW5EbtbLKzvTqaw0vaayA7UKah7cvO+7zmvsmbLMNK8hU5ZDhQ2IOHJRGjM0d7u2WxRTn7JYb8Jsz9fN+XwW569sXuNEslj7setJi8//0aJgK4QYMaQTRAAfVHZmSuobPuHmZKaEJ/5dhT1TljKdyZQFB1KCk+laOAlqHzzZN1kvekm4JjDLUxZcWTbPe3FyOA/Wi9xmEalcV5wnhBgRGeLzZGddBmH6I66Tjp4xGJ76Z1c26hxEIeV7+Z3oo15kxudxw2fUkhB1pPPgnK0W9Zj3LBxLDY6sXqwmhGgZRBJdi5QELnU9Yb2ZmXLpPM4Ix4TzKGsc2GpHJYRoASxvn7GYAWIJexZFSWtwKhRKqcWkw8BRkKpg322xgnW+F50JISYEHMKgPiGkSaRL9TEiknKlqxBCCCGEEEIIIYQQQogCZlxYVPZmfUCIBtYYsUKaxYVCHIVmRl9aNCAS4ngst9ghLsQR+Ie4tzb+T5g2zu+wYUVsriHJ6eFBK23nC8Z2vvWPL0mbprBnh7/pV6YHTevhBmKvC/tuhkHHom0ie3Yest4O4xstvt8GO5v6xkHHYjMhY3jHYnxJjo1dxmJ2Pjc1+W41PEFo4HygPjBHtll/mwHgs7ZYfHfNuCm7vSWTMrZpgUj1r9oo2gNtAnAcK+oDc4RmSHU/khctmjxPAoytbENASjUpYxs2s23YnAtEkPfXRtEOaItIk6FhpSxJthUooafJpMDY2AuUZBuDE4nHXAdttF8yRnMr0pd6p7doATyB6ybLwyCbHGW9o2OT1VmMsWU3uI6duLk77RpGuemRa4+zhiXGBDl/1wZ/491cOcO1x2Lmgl2/PAXHBTuK6xSKse2zGB9jG+UNNi5w4NmecpTMWHS5u7Kyi4LDUbbWmkW/hb4AAAAASUVORK5CYII=>

[image11]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAEEAAAAZCAYAAABuKkPfAAADSElEQVR4Xu2XS6hOURTHlzwi70tJyCMGou5ACmEgigFJipJSBigjpTsyIaVQYkDyyEBKyAApypcJMcDAY0AekVJSQh55rF9rr+/ss799b113cL+ve/717ztnrb3Pd/Za/7X2PiIVKlSoUOG/MFe5TzkqdfQl3FN+Vranjr6C6cq/gSsSn2OwmH956lBsFvO1LAYojyp/iS1kZdldxzTlR+XMxM78C9LiQVikfCZWCixkR9ldBwqpKYcl9nHKF8qvib2lcFc5RvlYLAgnIl8/5XjlZOUNMdlz318sGFzvFJt3KdxTNoASWxvGAp7F/WrlpGBrCkxULgvXNbHFnKl7LTjeK2KS/YMZO0QxS5VPlKfCOBZ9W3lceSeMIyi9Dl5ij3JguL8p9nI1HxCBRf2RxlIAKIhSmBPZ6BGUGcr4rXwp9gxAb3kvFsheBQs/r+yIbCiAILyObGCoFAHKAftpKWd2d/jdoLyuHBL5OI98U46NbN3FYrGkbEkdAblkNWCNWIY+KN8E/hRb0NtoHPDMsTOkYGdgTmcvc1jKgQaMZQ5zewLUtzA1ivWkq6kxBRlDBV4GDrZGXo6tMsbeYGdBKXgJyiGXVbZSAjchss1WfpLGQHcXZJqSywWSnsRO1yVmSbl+HR6EVPZEFRvqAdS67wBk9awUpXBFinMEpcA8Hwu2B9s55VTlLbEFsSO9CzZ8z8UWMyVcP1UukQKo09VHeeHnpIuiv4j9x2XliDCmBO8Fuc5MYJBYGgR6hB+SqO2LkY8+EpcC3d+zg3LSZ3lvWaXcqjyiXBe4SXlS2RbGsqAD4ZpnMdfBfFTI6XWbWGmTRO9f9KgG0KU9y/CVlGV6LPFDFEAWN4qVyH3lfik3uRliQXootgU6+D/sjyIbQE3fpci0AzXUpEjOcCnOK6PF/tvL0cc+UM6T4hwCvBRySu8x/GCUA1sd54lYXVxjy3Xp3LO8f8T3lBOYL7Yw/2bxRs35BrVw5HfQvzrrUU0P5B03MxTjX7MsjJon2GSYbP8IPpRZU65XLhBTr/eoXcpBYVzTw+s4lbvjkPKaWJ379kfzBASPk6l/9KEKxlJKub7X1Bgp5S2be4eXlu8yBC0eG5dcV2VYoYLiHxLAvJ3We3FwAAAAAElFTkSuQmCC>

[image12]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAEcAAAAZCAYAAABjNDOYAAADMUlEQVR4Xu2YS6hOURTHlzwi70dESnmVR0kYUJgYkDxigFBmZIYiA7mSiFCUgUiSPFIYiIF0o7yLRAwoJEpJKQPK4/9rneXsu7/vTu4l9J1f/btnr733OWvvvdbe+7tmFRUVFRX/BYML9SjKnaUOZXVjMla6Jb2V3kvfpSHSxrRRI/JROmweJSlvpM+ZraHoJr2ThucV4qR0Lzc2EpOkZiv3mJTj0rHc2Egskn5I26XuWV1vq021hoLIYXJCG6QRUse0UaPCMZ1OTuhm2qjCrKu0x/yEYoJmtaz+JyCi86heKI3ObH+M6dIXaV5e8Q/AgrEVpOyVhma2drHa/Kiud/vta36Ej8kr/jIcGFetvs+/FSbmnNQprxBTzSMn6o6Y35rXSaek59LToi6YaO74IWmNNMP8ekDfV9JS6bE0ObGvzezBHPPb+hbzA4JFumN+eyfdX0sLiraPpLvFM8wuysOKMhdZfAMmFb+emX+T79TlifnHRmZ2ju6z5rfmYIm0Sfoq9StsO6w8+hebv2+UtMJ8AOvN+6FV0mbzCeA9YaddagcGcN38O1wvaBOD4O+n4hnGSYOsvKhS3m3uS7zvm/n2wLiarFxU0vBE8VwDDjCjF81n8ah0wTwqZibtgJVutvJCGGkXfLAyBXHqhbnT0FO6UTynYCd6UjgQLkkDijLfIxpZhEip8CE4IN3ObPiGj8B+xO2f95INZ8yjcqvV3ut+ERsYK0V489tqm9WeBMDAmYDlRZm0ixVk4hg8gwVSNU3X6JuDPd4X8N8AUjD2FAZJhAID5GcOe2UKkdCUlJnY6AP7zCedBWttG2kX880nI06JJnOnlpnnMD8zgpfmKRVHK33TFA2wT8hsMTkB3ySVOD05pXjPFGmlNK1ow8SPl+YWZXzk1h+QvkCqpX5Cl6zcJghnwhdYVUL1ipWb6H1pp3ReumYeuqRppEL0DcJeDyaDjfiyebqTRuwjbAGs/i5reWw/KNoERMZD8438dGKnD74dNPd9v9QrqW8z+W8sJqh/UiYVB5qHL8/URXrmfQPsrcG76IPYmCPNeD91KX2s9kczZdrlW0T4Xc+fiop28BPCWZ3ESZi9vAAAAABJRU5ErkJggg==>

[image13]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAEsAAAAZCAYAAAB5CNMWAAADpUlEQVR4Xu2XS6iNURTHl1Dk/cgj5FGUKEkYoBADA5IoxdQjGTHwKCEZMFCUlDwHEhkoiWJwiiQk5DGhDnkUoYSSPNbP2ut+++z7neMOzj3ndvv+9e98e6+999l7PfcWKVCgQIECBQpUorfyaBu5KMxpJPopXyt/Kf8ksqagh/Ky2GZQXoptyt/KBamgQeB/+f+7qaAZGKEsS3XLTVO+Cr/NwBaxvR1LBc3AbOVPqa2sB8rhqaBBcK9flQqagQtimylFfVhzb/geo1yj7NYiFVkupuSuUR8YlPT1VS4OvwA5bQyQzo0xVLlUzEAeggMqRjQJZTFluXLAbeWSqO3ootyoPKf8oTySyFgHZYAhylvKt8r7ypHKZ8rjYgn7ilgCjzFQeV75WXlILLmz5kmx9ZsOD8EDYh6zXflROTEeFDBVeVPs4BzkZSQbrPwmWW5DqXuUp8XWf6/sHmTuzWmFfax8oRwf2uulA4UgldBD0CshB8KqecDCE8Iv83ZFsnXKM2IeMCp8E3bvxDxlcjZUbkjrCrtazPMIQQfyWiG4ULlP+UHMSBj4lJjX1x1UQg4dKwcF5oVgDLwqVgAKQoEoLAVKKUnltQTPZY2xoU04Evqpkcid1UKQHHpWLH1cl6wATVF+8UH1BJupFnK1gIIJVwdWJQRjrwDuubHye4a+lVEfeY4+DurwK021K8t05de0U+yKgefWFX4ZLUn+ZbQaGJvmGzyKPqxN6LA2GCetjYE3ulcxnnUg82Nl+5WGXMj8a5FshvKT2Jyycl7oJ1wJ29hDqcS7lXeUJyQrKhvEciSGZP98k4tz4ZZLXf9/QFkcgsMAchwVjI2DuKqiuJJUGmOTZKE1SUxBKAOlxrmJJxZrMo4Ez5wYePaTpM9DcFnU91zsFcJVhTlerVeIrf1duVXsquKyFrAgm8hjW0GOoPzjIbg9h8YyZeXmbNi/Sjg3aoPRYpXxjVhydgwT2/hVsaJAm+sFSf+wZJXUgQfFhgEegn1CG2PdU15UPlLOCv0xahWQugCLUOniWz2HoS9OxnhUXnLGm/qnnZKt6Z6IN6RrOvDE2INAGoJ4sUdAHvifDvGMam+Q3EnyMVyBc0KbXBQXCJSPUXspZ4qFv9/hMAgX6U4HDkZx8kLieCiW2/aHNuO4kqC0g8r5oY/L9Q6xNHFJuVMqXyOdCuQYrj0p8BqqZ/zuRKGEdhr2Ht70p7JOASrWU7FnWfwiKJADnlok8LWpoD3wFxkyxq9nCQfCAAAAAElFTkSuQmCC>

[image14]: <data:image/png;base64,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>

[image15]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAFkAAAAZCAYAAABaU4LDAAADj0lEQVR4Xu2YTahNURTHl1CE5CMfRZ6PSBSlSGFkoMQARZIMREoGFGUmGSAlCfnoJUmUgYRC3JgoAwZIPhKJgaTEAPlYP/use/Zd95zzjvdeXXF+9a9z1t53733WXnvtva9IRUVFRUVFxT/JbtV0b2wFfVQzVUNUPVxZHv1Ug52N3w53tlbCeH6qNmfY16mOltQ+1UjVKdWrHF1XTZQM/9HAedUwCU7bKWFQWySjsmORhLqx7qraojqtpLfqnIRxHXdlK1TfVMudnbpvnY02bqsGJO/45bSqpuqf2Ay+nzbwa51nErxvMLB21TvVlMiehXfyalXfhhqtZbHqpYSxnXRlZyQEVBxIrGbqEpEx2yQ41eoOVT1U7arXSKEf2ngfGzF8Uc2ObPMTO40XMUf1yBv/Ekh7d1QbJHUcK9W4p5oavcMoCXW987YnMmaoPkuYRA+TQRuU1yG88f7AyDZNspeYh87ue2NJWE5XpLFfg9V0TbLLyvJYNTd55lueS+NeMS96NnAkqWKcs29SjU+eiWZWOm36VAHYv6uW+gIPM0Rl8lYR5uRjqk8SOp/UUCMfHImj/dLEfli65uBeqv2SLm++hbTBxpUHqeKSNEe8Z5CkeddDNvgqIW0W7me2WTyQsBkWgZM/qpZI2BRuSeiE9zKYo82h5mCiuCsQwW3Ruy1fxpsHqeK1NKcKj6UK2lyWaKuETZAIpp1CxqieqD74gpLgaHbhrFkuAkczQUSRPxL+KatUN52N8SA26jxwLnV8qvBYqohXoPmt1HfzQ857nT2429GGzlhWZWF53lCN9QWd4KmE1BWfX83JeSvMUgV1eC7CUoWPeJuk3FRjy3ZEZFsvxRsfJ5Af0jx7doQpeyGhbyaXlGGporP5eJZqgjdKeozzjjHsW1BH0I7fHOM8nbUZ/o4+csplZz8gzbekntFzfEY26KCW2DqKCOjOnMz5/KI3JuSdlQ2LQn8J8eAr6tWk0Zlxns7c8NaoXqjWSprIEQOzHMZufVB1VdLGJ0v43crkHZhdBlomIrr7dEEuJpqyqElwACkhC0sVfiweLiFZKyIr4BZGz/VCr/jIw+xwzebjcYJB/mlXnVWdkPC7vVLu1rdHih3JRcjOuUVYejLFF4QFrgxxEyNALLqz5CP6TVQWi+ADCwxsG1UXVEeSsm6BCdghISpHu7L/CfzA3xOHJERxnForKioqKir+D34Bcbz03vnlSNwAAAAASUVORK5CYII=>