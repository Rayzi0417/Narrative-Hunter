import sys
import io
import os
import time
import pandas as pd
import tushare as ts
import akshare as ak
from bertopic import BERTopic
from sentence_transformers import SentenceTransformer
from openai import OpenAI
from datetime import datetime, timedelta

# 导入 Module A v2.0: 多源数据采集模块
from data_loader import merge_all_sources, get_weighted_contents, get_original_contents

# 导入 Module B: 标的映射模块
from mapper import map_narrative_to_stocks

# --- 0. 基础配置 ---
# 安全设置 UTF-8 编码（避免重复包装）
def _safe_utf8_stdout():
    if hasattr(sys.stdout, 'reconfigure'):
        try:
            sys.stdout.reconfigure(encoding='utf-8')
        except:
            pass
    elif sys.stdout and not sys.stdout.closed and hasattr(sys.stdout, 'buffer'):
        try:
            sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', line_buffering=True)
        except:
            pass

_safe_utf8_stdout()

# 【API 配置】
TUSHARE_TOKEN = "5ad22032fe76d18a463766742275d07b399fe5b7988a2420891fa045"
# 豆包/Volcengine 配置 (兼容 OpenAI SDK)
DOUBAO_API_KEY = "96151b42-e4f2-4935-b3c9-8c06d7c142e1"
DOUBAO_BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"
DOUBAO_MODEL_ID = "ep-m-20260116162600-qkpxj"

# 硬件配置
DEVICE = "cuda"  # 你的 4090D 显卡

# --- 1. 数据采集 (Ingestion) ---
def fetch_real_news():
    """
    获取新闻数据。
    数据源优先级：
    1. AKShare（免费无限制，推荐）
    2. Tushare（需要积分，有频率限制）
    3. 模拟数据（兜底方案）
    """
    # 数据源选择：'akshare', 'tushare', 'demo'
    DATA_SOURCE = 'akshare'
    
    if DATA_SOURCE == 'demo':
        return generate_demo_news()
    
    if DATA_SOURCE == 'akshare':
        return fetch_akshare_news()
    
    if DATA_SOURCE == 'tushare':
        return fetch_tushare_news()
    
    return generate_demo_news()


def fetch_akshare_news():
    """使用 AKShare 获取财经新闻（免费无限制）"""
    print("📡 正在通过 AKShare 获取财经新闻（免费无限制）...")
    
    all_news = []
    
    try:
        # 方案1：东方财富财经快讯
        print("   -> 获取东方财富财经快讯...")
        try:
            df_em = ak.stock_info_global_em()
            if df_em is not None and len(df_em) > 0:
                print(f"   -> 东方财富快讯: {len(df_em)} 条")
                # 提取标题/内容
                if '内容' in df_em.columns:
                    all_news.extend(df_em['内容'].tolist())
                elif 'content' in df_em.columns:
                    all_news.extend(df_em['content'].tolist())
        except Exception as e1:
            print(f"   -> 东方财富快讯失败: {e1}")
        
        # 方案2：同花顺财经快讯
        print("   -> 获取同花顺财经快讯...")
        try:
            df_ths = ak.stock_info_global_ths()
            if df_ths is not None and len(df_ths) > 0:
                print(f"   -> 同花顺快讯: {len(df_ths)} 条")
                if '内容' in df_ths.columns:
                    all_news.extend(df_ths['内容'].tolist())
                elif 'content' in df_ths.columns:
                    all_news.extend(df_ths['content'].tolist())
        except Exception as e2:
            print(f"   -> 同花顺快讯失败: {e2}")
        
        # 方案3：富途牛牛快讯
        print("   -> 获取富途牛牛快讯...")
        try:
            df_futu = ak.stock_info_global_futu()
            if df_futu is not None and len(df_futu) > 0:
                print(f"   -> 富途牛牛快讯: {len(df_futu)} 条")
                if '内容' in df_futu.columns:
                    all_news.extend(df_futu['内容'].tolist())
                elif 'title' in df_futu.columns:
                    all_news.extend(df_futu['title'].tolist())
        except Exception as e3:
            print(f"   -> 富途牛牛快讯失败: {e3}")
        
        if not all_news:
            print("❌ AKShare 未获取到数据，切换到模拟数据模式")
            return generate_demo_news()
        
        # 去重和清洗
        all_news = list(set(all_news))  # 去重
        all_news = [n for n in all_news if n and len(str(n)) > 10]  # 过滤空值和过短内容
        
        print(f"✅ AKShare 获取成功！共 {len(all_news)} 条有效新闻")
        
        # 限制数量，避免处理过多数据
        if len(all_news) > 500:
            all_news = all_news[:500]
            print(f"   -> 限制为前 500 条进行分析")
        
        return all_news, all_news  # 内容和标题相同
        
    except Exception as e:
        print(f"❌ AKShare 数据获取失败: {e}")
        import traceback
        traceback.print_exc()
        return generate_demo_news()


def fetch_tushare_news():
    """使用 Tushare 获取新闻（需要积分，有频率限制）"""
    print("📡 正在连接 Tushare 获取数据...")
    try:
        pro = ts.pro_api(TUSHARE_TOKEN)
        
        today = datetime.now().strftime('%Y%m%d')
        week_ago = (datetime.now() - timedelta(days=7)).strftime('%Y%m%d')
        
        df = None
        
        print("   -> 尝试获取新浪财经新闻...")
        try:
            df = pro.news(src='sina', start_date=week_ago, end_date=today)
            print(f"   -> 获取到: {len(df) if df is not None else 0} 条")
        except Exception as e:
            print(f"   -> 新闻接口限制: {e}")
        
        if df is None or len(df) == 0:
            print("❌ Tushare 未获取到数据，切换到模拟数据模式")
            return generate_demo_news()
        
        # 清洗
        if 'content' in df.columns:
            mask = df['content'].str.len() > 10
            df_clean = df.loc[mask].copy()
        else:
            df_clean = df.copy()
        
        if 'title' in df_clean.columns:
            df_clean.drop_duplicates(subset=['title'], inplace=True)
        
        print(f"✅ Tushare 获取成功！共 {len(df_clean)} 条有效新闻")
        
        contents = df_clean['content'].tolist() if 'content' in df_clean.columns else []
        titles = df_clean['title'].tolist() if 'title' in df_clean.columns else []
        
        return contents, titles
    
    except Exception as e:
        print(f"❌ Tushare 数据获取失败: {e}")
        return generate_demo_news()


def generate_demo_news():
    """生成模拟新闻数据，用于演示系统功能"""
    import random
    
    print("📰 使用模拟新闻数据进行演示...")
    
    # 当前热门 A 股主题
    themes = {
        "商业航天": [
            "商业航天概念股集体拉升，蓝箭航天成功发射",
            "星际荣耀完成新一轮融资，估值突破百亿",
            "商业航天产业链加速发展，多家公司获政策支持",
            "民营火箭公司订单激增，商业航天迎来黄金期",
            "商业航天板块大涨，资金持续流入",
            "航天科技集团发布商业航天白皮书",
            "低轨卫星星座建设提速，商业航天需求旺盛",
            "商业航天公司竞相布局可复用火箭技术",
            "商业航天产业规模预计2030年达万亿",
            "多地出台商业航天扶持政策，产业迎利好",
        ],
        "固态电池": [
            "固态电池技术突破，宁德时代发布新产品",
            "固态电池量产在即，多家车企加速布局",
            "固态电池概念股涨停潮，市场关注度飙升",
            "比亚迪固态电池项目获重大进展",
            "固态电池成本下降，商业化进程加快",
            "固态电池产业链公司业绩大增",
            "固态电池能量密度突破500Wh/kg",
            "固态电池安全性获验证，通过针刺测试",
            "固态电池材料供应商订单饱满",
            "固态电池2026年有望大规模量产",
        ],
        "AI算力": [
            "AI算力需求爆发，服务器厂商订单激增",
            "英伟达GPU供不应求，国产替代加速",
            "AI大模型训练推动算力基础设施建设",
            "算力中心建设提速，多地规划数据中心",
            "AI算力概念股持续走强，龙头公司创新高",
            "国产AI芯片进展顺利，性能接近国际水平",
            "AI算力租赁市场快速增长",
            "算力板块资金净流入，机构看好后市",
            "AI算力产业链迎来景气周期",
            "云计算巨头加大算力投资",
        ],
        "低空经济": [
            "低空经济政策密集出台，产业迎来风口",
            "eVTOL适航认证加速，商业化临近",
            "低空经济概念股集体涨停",
            "无人机配送试点扩大，物流效率提升",
            "低空空域管理改革推进，行业受益",
            "多地规划低空经济产业园",
            "低空经济万亿市场待开发",
            "飞行汽车公司完成新一轮融资",
            "低空经济基础设施建设加速",
            "城市空中交通UAM成为新赛道",
        ],
        "光伏": [
            "光伏组件价格企稳回升，行业拐点来临",
            "光伏出口数据亮眼，海外需求旺盛",
            "光伏龙头公司扩产计划落地",
            "N型电池技术加速渗透，效率提升",
            "光伏行业产能过剩担忧缓解",
            "分布式光伏装机量创新高",
            "光伏储能一体化项目增多",
            "光伏板块估值修复，机构加仓",
            "光伏出海加速，东南亚市场大增",
            "光伏行业整合加速，龙头优势凸显",
        ],
    }
    
    # 生成混合新闻
    all_titles = []
    for theme, titles in themes.items():
        # 每个主题随机选择 8-12 条
        count = random.randint(8, 12)
        selected = random.sample(titles, min(count, len(titles)))
        all_titles.extend(selected)
    
    # 打乱顺序
    random.shuffle(all_titles)
    
    print(f"✅ 生成了 {len(all_titles)} 条模拟新闻标题")
    print(f"   包含主题: {', '.join(themes.keys())}")
    
    return all_titles, all_titles  # 内容和标题相同

# --- 2. 叙事发现 (Discovery Engine) ---
def run_narrative_engine(docs):
    print("🚀 启动本地叙事引擎 (Powered by RTX 4090 D)...")
    print("   -> 加载 BGE-M3 向量模型...")
    embedding_model = SentenceTransformer('BAAI/bge-m3', device=DEVICE)
    
    print("   -> 正在进行向量聚类 (BERTopic)...")
    # 初始化模型，min_topic_size=5 表示至少5条新闻才能构成一个叙事
    topic_model = BERTopic(embedding_model=embedding_model, min_topic_size=5, verbose=True)
    topics, probs = topic_model.fit_transform(docs)
    
    freq = topic_model.get_topic_info()
    print(f"✨ 发现 {len(freq) - 1} 个潜在叙事簇！(Topic -1 为噪音)")
    return topic_model, freq

# --- 3. AI 分析师 (Analyst Agent) ---
def analyze_topic_with_llm(topic_id, keywords, representative_docs):
    print(f"🤖 AI 分析师正在解读主题 {topic_id}...")
    
    client = OpenAI(api_key=DOUBAO_API_KEY, base_url=DOUBAO_BASE_URL)
    
    prompt = f"""
    你是华尔街顶级策略分析师。我利用算法从A股新闻中聚类出了一个热点话题。
    
    【关键词】：{keywords}
    【代表性新闻】：
    {representative_docs}
    
    请按以下格式输出分析报告（不要废话）：
    1. 【叙事命名】：(用4-6个字概括，如"低空经济爆发")
    2. 【SIR阶段】：(潜伏期 / 爆发期 / 衰退期) - 基于席勒叙事经济学判断。
    3. 【强度评分】：(0-100分)
    4. 【简评】：一句话点评该叙事对股价的潜在驱动力。
    """

    try:
        response = client.chat.completions.create(
            model=DOUBAO_MODEL_ID,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"❌ LLM 调用失败: {e}"

# --- 4. 叙事命名提取 (从 LLM 分析中提取叙事名称) ---
def extract_narrative_name(llm_analysis: str, fallback_keywords: str) -> str:
    """从 LLM 分析结果中提取叙事命名"""
    # 尝试从 LLM 输出中提取【叙事命名】
    if "【叙事命名】" in llm_analysis:
        try:
            start = llm_analysis.find("【叙事命名】") + len("【叙事命名】")
            end = llm_analysis.find("\n", start)
            if end == -1:
                end = len(llm_analysis)
            name = llm_analysis[start:end].strip()
            # 去掉可能的序号和符号
            name = name.replace("：", "").replace(":", "").strip()
            if name and len(name) > 0:
                return name
        except:
            pass
    
    # 回退：使用第一个关键词
    first_keyword = fallback_keywords.split(",")[0].strip()
    return first_keyword


# --- 主程序 ---
def main():
    # 1. 获取数据 (使用 Module A v2.0 多源数据采集)
    USE_V2_LOADER = True  # 使用升级版数据加载器
    
    if USE_V2_LOADER:
        df, docs = merge_all_sources()
        if not docs:
            print("❌ 未获取到数据")
            return
        # 使用加权内容进行聚类（权重标签会影响向量化结果）
        weighted_contents = get_weighted_contents(docs)
        original_contents = get_original_contents(docs)
        contents = weighted_contents
        titles = original_contents  # 用于显示
    else:
        contents, titles = fetch_real_news()
        if not contents:
            return

    # 2. 运行引擎
    topic_model, topic_info = run_narrative_engine(contents)  # 使用加权内容进行聚类

    # 3. 展示热点报告
    print("\n" + "="*60)
    print(f"📊 {datetime.now().strftime('%Y-%m-%d')} A股叙事雷达日报")
    print("="*60 + "\n")

    # --- 功能开关 ---
    ENABLE_LLM = True       # LLM 分析开关
    ENABLE_MAPPER = True    # 标的映射开关（Module B）
    
    # 遍历前 5 个热点 (跳过 Topic -1，那是噪音)
    top_topics = topic_info.head(6) 
    
    for index, row in top_topics.iterrows():
        topic_id = row['Topic']
        if topic_id == -1:
            continue  # 跳过噪音
        
        count = row['Count']
        keywords = topic_model.get_topic(topic_id)
        keyword_str = ", ".join([k[0] for k in keywords[:5]])
        
        # 获取代表性文档用于给 LLM看
        representative_docs = topic_model.get_representative_docs(topic_id)
        
        print(f"🔥 [热点 #{topic_id}] (热度: {count} 条新闻)")
        print(f"   关键词: {keyword_str}")
        
        # --- LLM 分析 ---
        narrative_name = keyword_str.split(",")[0].strip()  # 默认使用第一个关键词
        
        if ENABLE_LLM:
            analysis = analyze_topic_with_llm(topic_id, keyword_str, representative_docs)
            print("-" * 30)
            print(analysis)
            print("-" * 30)
            # 从 LLM 分析中提取叙事命名
            narrative_name = extract_narrative_name(analysis, keyword_str)
        else:
            print("   (LLM 分析已关闭)")
        
        # --- Module B: 标的映射 ---
        if ENABLE_MAPPER:
            print(f"\n📈 正在映射标的: {narrative_name}")
            try:
                mapping_result = map_narrative_to_stocks(
                    narrative_name, 
                    top_concepts=2,  # 匹配 2 个概念板块
                    top_stocks=3     # 每个板块取 3 只龙头股
                )
                
                # 打印匹配的概念板块和龙头股
                if mapping_result['concepts']:
                    print(f"\n   🏷️ 匹配概念板块:")
                    for concept in mapping_result['concepts']:
                        print(f"      - {concept['name']} (相似度: {concept['similarity']:.2f})")
                    
                    print(f"\n   🏆 龙头股 Top 3:")
                    for i, stock in enumerate(mapping_result['all_top_stocks'][:3], 1):
                        change_str = f"+{stock['change_pct']:.2f}%" if stock['change_pct'] >= 0 else f"{stock['change_pct']:.2f}%"
                        print(f"      {i}. {stock['code']} {stock['name']}: {change_str}")
                else:
                    print("   ⚠️ 未找到匹配的概念板块")
                    
            except Exception as e:
                print(f"   ❌ 标的映射失败: {e}")
        
        print("\n" + "-"*60 + "\n")
    
    # 4. 报告完成
    print("="*60)
    print("✅ A股叙事雷达日报生成完毕！")
    print("="*60)

if __name__ == "__main__":
    main()
