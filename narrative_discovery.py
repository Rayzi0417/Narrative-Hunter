"""
叙事发现模块 v2.0
专注于发现真正的"叙事"（概念、主题、故事），而非噪音

核心改进：
1. 从人气榜股票反推热门概念
2. 过滤掉公告类、财报类噪音
3. 使用 LLM 提取新闻中的核心叙事主题
"""

import network_config

import sys
import io
import akshare as ak
import pandas as pd
from typing import List, Dict, Tuple, Optional
from datetime import datetime
from collections import Counter
import re
import logging

# UTF-8 输出
def _safe_utf8_stdout():
    if hasattr(sys.stdout, 'reconfigure'):
        try:
            sys.stdout.reconfigure(encoding='utf-8')
        except:
            pass

_safe_utf8_stdout()

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


# ==================== 噪音关键词过滤 ====================

NOISE_KEYWORDS = [
    # 公告类噪音
    '公告', '披露', '减持', '增持', '回购', '质押', '解押', '停牌', '复牌',
    '年报', '季报', '半年报', '业绩预告', '业绩快报',
    '股东大会', '董事会', '监事会', '高管', '辞职', '任命',
    '发行', 'IPO', '配股', '可转债', '定增',
    # 交易类噪音
    '涨停', '跌停', '封板', '炸板', '竞价', '龙虎榜',
    '大单', '主力', '资金流', '成交', '换手',
    # 时效类噪音
    '收盘', '开盘', '盘中', '尾盘', '早盘',
]

def is_noise_content(text: str) -> bool:
    """判断内容是否为噪音"""
    if not text:
        return True
    
    # 太短的内容
    if len(text) < 20:
        return True
    
    # 包含过多噪音关键词
    noise_count = sum(1 for kw in NOISE_KEYWORDS if kw in text)
    if noise_count >= 2:
        return True
    
    # 主要是数字的内容（财务数据）
    digit_ratio = sum(c.isdigit() for c in text) / len(text)
    if digit_ratio > 0.3:
        return True
    
    return False


# ==================== 叙事关键词库 ====================

NARRATIVE_KEYWORDS = {
    # 科技叙事
    'AI算力': ['AI', '人工智能', '大模型', 'ChatGPT', 'GPT', 'DeepSeek', '算力', 'GPU', '英伟达', 'NVIDIA', '数据中心'],
    '半导体': ['半导体', '芯片', '晶圆', '光刻机', 'ASML', '先进制程', 'EDA', 'Chiplet', '封装'],
    '机器人': ['机器人', '人形机器人', '具身智能', '特斯拉', 'Optimus', '减速器', '伺服电机', '谐波'],
    '自动驾驶': ['自动驾驶', '智驾', '智能驾驶', '激光雷达', 'L3', 'L4', '车路云', '萝卜快跑'],
    
    # 新能源叙事
    '固态电池': ['固态电池', '半固态', '全固态', '电解质', '硫化物'],
    '锂电池': ['锂电', '锂电池', '宁德', '比亚迪电池', '正极', '负极', '隔膜', '电解液'],
    '光伏': ['光伏', '太阳能', '硅料', '硅片', '组件', 'TOPCon', 'HJT', 'BC电池', '逆变器'],
    '储能': ['储能', '新型储能', '电化学储能', '抽水蓄能', '液流电池'],
    '氢能': ['氢能', '燃料电池', '绿氢', '电解槽', '加氢站'],
    
    # 战略叙事
    '商业航天': ['商业航天', '卫星', '火箭', '星链', '低轨', '遥感', 'SpaceX', '蓝箭', '航天'],
    '低空经济': ['低空经济', 'eVTOL', '飞行汽车', '无人机', '空管', '适航', '亿航'],
    '国产替代': ['国产替代', '自主可控', '信创', '国产化', '卡脖子', '去美化'],
    '军工': ['军工', '国防', '航空', '导弹', '雷达', '北斗', '舰艇'],
    
    # 资源叙事
    '黄金': ['黄金', '黄金股', '金矿', '贵金属', '避险'],
    '有色金属': ['有色', '白银', '铜', '铝', '锂矿', '稀土', '钴', '镍', '锡'],
    '石油': ['石油', '原油', '油气', '页岩', '天然气', '中石油', '中石化'],
    '煤炭': ['煤炭', '煤矿', '动力煤', '焦煤'],
    
    # 消费叙事
    '消费复苏': ['消费', '内需', '复苏', '促消费', '以旧换新', '家电'],
    '白酒': ['白酒', '茅台', '五粮液', '泸州', '汾酒', '洋河'],
    '医药': ['医药', '创新药', 'CXO', '医疗器械', '中药'],
    '出海': ['出海', '跨境电商', '外贸', '一带一路'],
    
    # 金融叙事
    '券商': ['券商', '证券', '牛市', '并购'],
    '银行': ['银行', '降息', '降准', 'LPR'],
    '地产': ['地产', '房地产', '保交楼', '城中村'],
    
    # 其他热点
    '央企改革': ['央企', '国企改革', '混改', '市值管理'],
    '并购重组': ['并购', '重组', '资产注入', '借壳'],
}


def extract_narrative_from_text(text: str) -> List[str]:
    """从文本中提取叙事主题"""
    found_narratives = []
    
    for narrative, keywords in NARRATIVE_KEYWORDS.items():
        for kw in keywords:
            if kw in text:
                found_narratives.append(narrative)
                break  # 一个叙事只计一次
    
    return found_narratives


# ==================== 从人气榜反推热门概念 ====================

def get_hot_concepts_from_stocks() -> List[Dict]:
    """
    从人气榜股票反推热门概念
    
    逻辑：
    1. 获取人气榜 Top 100 股票
    2. 获取每只股票所属的概念板块
    3. 统计哪些概念出现频率最高
    """
    print("\n📊 从人气榜反推热门概念...")
    
    hot_concepts = []
    
    try:
        # 获取人气榜
        df_hot = ak.stock_hot_rank_em()
        if df_hot.empty:
            return []
        
        # 标准化列名
        df_hot.columns = ['排名', '代码', '名称', '最新价', '涨跌额', '涨跌幅']
        
        # 取 Top 30 热门股票
        top_stocks = df_hot.head(30)
        print(f"   人气榜 Top 30: {', '.join(top_stocks['名称'].head(5).tolist())}...")
        
        # 统计股票名称中的概念关键词
        all_narratives = []
        for _, row in top_stocks.iterrows():
            stock_name = row['名称']
            # 从股票名称推断叙事
            for narrative, keywords in NARRATIVE_KEYWORDS.items():
                for kw in keywords:
                    if kw in stock_name:
                        all_narratives.append(narrative)
        
        # 统计频率
        narrative_counts = Counter(all_narratives)
        
        # 转换为结果格式
        for narrative, count in narrative_counts.most_common(5):
            # 找到相关股票
            related_stocks = []
            for _, row in top_stocks.iterrows():
                stock_name = row['名称']
                for kw in NARRATIVE_KEYWORDS.get(narrative, []):
                    if kw in stock_name:
                        related_stocks.append({
                            'code': row['代码'],
                            'name': stock_name,
                            'change_pct': row['涨跌幅'],
                        })
                        break
            
            hot_concepts.append({
                'narrative': narrative,
                'hot_count': count,
                'keywords': NARRATIVE_KEYWORDS.get(narrative, [])[:5],
                'stocks': related_stocks[:5],
            })
        
        if hot_concepts:
            print(f"   发现热门概念: {[c['narrative'] for c in hot_concepts]}")
        
    except Exception as e:
        logger.error(f"获取热门概念失败: {e}")
    
    return hot_concepts


# ==================== 叙事-概念板块映射 ====================

NARRATIVE_TO_CONCEPT = {
    # 科技
    'AI算力': ['AI算力', 'AI应用', 'AI语料', '算力', 'ChatGPT', '人工智能'],
    '半导体': ['半导体', '芯片', '第三代半导体', '存储芯片', '封装', 'EDA'],
    '机器人': ['机器人', '人形机器人', '减速器', '工业机器人'],
    '自动驾驶': ['自动驾驶', '智能驾驶', '激光雷达', '车联网'],
    
    # 新能源
    '固态电池': ['固态电池', '锂电池', '钠离子电池'],
    '锂电池': ['锂电池', '正极材料', '负极材料', '电解液'],
    '光伏': ['光伏', 'TOPCon', 'HJT', '逆变器', '光伏设备'],
    '储能': ['储能', '电化学储能', '液流电池'],
    '氢能': ['氢能', '燃料电池', '电解槽'],
    
    # 战略
    '商业航天': ['商业航天', '卫星', '低轨卫星', '航天'],
    '低空经济': ['低空经济', '无人机', 'eVTOL', '通用航空'],
    '国产替代': ['国产替代', '信创', '自主可控'],
    '军工': ['军工', '国防军工', '航空装备', '导弹', '雷达'],
    
    # 资源
    '黄金': ['黄金', '贵金属'],
    '有色金属': ['有色金属', '铜', '铝', '稀土'],
    
    # 金融
    '券商': ['券商', '证券'],
    '并购重组': ['并购重组', '资产重组', '股权转让'],
    '央企改革': ['央企改革', '国企改革'],
}


def get_stocks_for_narrative(narrative: str) -> List[Dict]:
    """
    为叙事匹配相关股票
    
    策略：
    1. 先匹配概念板块
    2. 从概念板块成分股中获取股票
    3. 用人气榜数据补充价格信息
    """
    import akshare as ak
    from sentence_transformers import SentenceTransformer
    from sklearn.metrics.pairwise import cosine_similarity
    
    stocks = []
    
    try:
        # 获取概念板块列表
        df_concepts = ak.stock_board_concept_name_ths()
        if df_concepts.empty:
            return stocks
        
        concept_names = df_concepts['name'].tolist()
        
        # 查找匹配的概念
        target_concepts = NARRATIVE_TO_CONCEPT.get(narrative, [narrative])
        matched_concepts = []
        
        for concept_name in concept_names:
            for target in target_concepts:
                if target in concept_name or concept_name in target:
                    matched_concepts.append(concept_name)
                    break
        
        # 如果没有精确匹配，用语义匹配
        if not matched_concepts and len(concept_names) > 0:
            try:
                model = SentenceTransformer('BAAI/bge-m3', device='cuda')
                narrative_vec = model.encode([narrative])
                concept_vecs = model.encode(concept_names[:100])
                
                sims = cosine_similarity(narrative_vec, concept_vecs)[0]
                top_idx = sims.argsort()[-2:][::-1]
                
                for idx in top_idx:
                    if sims[idx] > 0.4:
                        matched_concepts.append(concept_names[idx])
            except:
                pass
        
        if not matched_concepts:
            return stocks
        
        # 获取人气榜数据（用于价格）
        df_hot = ak.stock_hot_rank_em()
        hot_dict = {}
        if not df_hot.empty:
            df_hot.columns = ['排名', '代码', '名称', '最新价', '涨跌额', '涨跌幅']
            for _, row in df_hot.iterrows():
                code = str(row['代码'])[-6:]
                hot_dict[code] = {
                    'price': float(row['最新价']),
                    'change_pct': float(row['涨跌幅']),
                }
        
        # 获取概念板块成分股
        for concept_name in matched_concepts[:1]:  # 只取第一个匹配的概念
            try:
                # 使用同花顺概念板块详情
                df_info = ak.stock_board_concept_info_ths(symbol=concept_name)
                if df_info.empty:
                    continue
                
                # 取前10只成分股
                for _, row in df_info.head(10).iterrows():
                    code = str(row.get('代码', ''))[-6:]
                    name = row.get('名称', '')
                    
                    if not code or not name:
                        continue
                    
                    # 从人气榜获取价格
                    price_info = hot_dict.get(code, {'price': 0, 'change_pct': 0})
                    
                    stocks.append({
                        'code': code,
                        'name': name,
                        'price': price_info['price'],
                        'change_pct': price_info['change_pct'],
                    })
                    
                    if len(stocks) >= 5:
                        break
                        
            except Exception as e:
                logger.warning(f"获取概念成分股失败 {concept_name}: {e}")
        
        # 如果从概念板块没找到，从人气榜按关键词匹配
        if not stocks:
            for _, row in df_hot.head(50).iterrows():
                stock_name = row['名称']
                keywords = NARRATIVE_KEYWORDS.get(narrative, [])
                for kw in keywords[:5]:
                    if kw in stock_name:
                        stocks.append({
                            'code': str(row['代码'])[-6:],
                            'name': stock_name,
                            'price': float(row['最新价']),
                            'change_pct': float(row['涨跌幅']),
                        })
                        break
                
                if len(stocks) >= 5:
                    break
        
    except Exception as e:
        logger.warning(f"为叙事 {narrative} 匹配股票失败: {e}")
    
    return stocks


# ==================== 从新闻中发现叙事 ====================

def discover_narratives_from_news(news_list: List[str]) -> List[Dict]:
    """
    从新闻列表中发现叙事主题
    
    Args:
        news_list: 新闻标题/内容列表
    
    Returns:
        叙事列表，按热度排序
    """
    print("\n📰 从新闻中发现叙事...")
    
    # 过滤噪音
    clean_news = [n for n in news_list if not is_noise_content(n)]
    print(f"   原始新闻: {len(news_list)} 条, 过滤后: {len(clean_news)} 条")
    
    # 提取叙事
    all_narratives = []
    narrative_news = {}  # 记录每个叙事相关的新闻
    
    for news in clean_news:
        found = extract_narrative_from_text(news)
        for narrative in found:
            all_narratives.append(narrative)
            if narrative not in narrative_news:
                narrative_news[narrative] = []
            narrative_news[narrative].append(news)
    
    # 统计频率
    narrative_counts = Counter(all_narratives)
    
    # 构建结果
    results = []
    for narrative, count in narrative_counts.most_common(10):
        results.append({
            'narrative': narrative,
            'news_count': count,
            'keywords': NARRATIVE_KEYWORDS.get(narrative, [])[:5],
            'sample_news': narrative_news.get(narrative, [])[:3],
        })
    
    if results:
        print(f"   发现叙事: {[r['narrative'] for r in results[:5]]}")
    
    return results


# ==================== 叙事阶段判断 ====================

def get_narrative_stage(news_count: int, hot_count: int, avg_change_pct: float) -> Tuple[str, int]:
    """
    基于 SIRS-V 模型判断叙事阶段
    
    核心逻辑：新闻热度 vs 股价变动 的背离
    
    Args:
        news_count: 新闻提及次数
        hot_count: 人气榜股票数量
        avg_change_pct: 相关股票平均涨幅
    
    Returns:
        (阶段名称, 买入优先级)
        优先级：100=最佳买点, 0=不要买
    """
    # 潜伏期：新闻多但股价没动（最佳买点！）
    if news_count >= 3 and hot_count == 0 and avg_change_pct < 3:
        return "🌱 潜伏期", 100
    
    # 早期扩散：新闻开始增多，股价微动
    if news_count >= 2 and hot_count <= 1 and avg_change_pct < 5:
        return "📈 早期扩散", 80
    
    # 爆发期：人气榜上有多只，已经涨了（晚了！）
    if hot_count >= 3 or avg_change_pct >= 7:
        return "🔥 爆发期(慎追)", 20
    
    # 扩散期：正在传播
    if news_count >= 2 or hot_count >= 1:
        return "📊 扩散期", 50
    
    # 休眠期
    return "💤 休眠期", 30


# ==================== 综合叙事发现 (V2: 关注潜伏期) ====================

def discover_top_narratives(news_list: List[str] = None, top_n: int = 5) -> List[Dict]:
    """
    叙事发现 V2：优先发现潜伏期叙事
    
    核心改进：
    1. 主要从新闻发现叙事（不是人气榜）
    2. 人气榜用于判断阶段（已爆发 vs 潜伏）
    3. 优先推荐"新闻热但股价没动"的叙事
    
    Args:
        news_list: 新闻列表
        top_n: 返回数量
    
    Returns:
        叙事列表，按"买入优先级"排序
    """
    print("\n" + "="*50)
    print("🔍 叙事发现 V2 (关注潜伏期)")
    print("="*50)
    
    all_narratives = {}
    
    # ===== 1. 从新闻发现叙事（主要信号）=====
    print("\n📰 Step 1: 从新闻发现叙事关键词...")
    if news_list:
        news_narratives = discover_narratives_from_news(news_list)
        for item in news_narratives:
            narrative = item['narrative']
            all_narratives[narrative] = {
                'narrative': narrative,
                'news_count': item['news_count'],
                'hot_count': 0,
                'avg_change_pct': 0,
                'keywords': item['keywords'],
                'stocks': [],
                'sample_news': item.get('sample_news', [])[:3],
                'stage': '',
                'priority': 0,
            }
        print(f"   新闻中发现: {[n['narrative'] for n in news_narratives[:5]]}")
    
    # ===== 2. 获取人气榜数据（用于判断阶段）=====
    print("\n📊 Step 2: 获取人气榜（用于判断阶段）...")
    hot_concepts = get_hot_concepts_from_stocks()
    
    for concept in hot_concepts:
        narrative = concept['narrative']
        
        # 计算平均涨幅
        stocks = concept.get('stocks', [])
        avg_change = 0
        if stocks:
            changes = [s.get('change_pct', 0) for s in stocks if s.get('change_pct')]
            avg_change = sum(changes) / len(changes) if changes else 0
        
        if narrative in all_narratives:
            # 这个叙事在新闻中出现过，更新人气榜信息
            all_narratives[narrative]['hot_count'] = concept['hot_count']
            all_narratives[narrative]['stocks'] = stocks
            all_narratives[narrative]['avg_change_pct'] = avg_change
        else:
            # 只在人气榜出现，没在新闻中出现（可能是老叙事）
            all_narratives[narrative] = {
                'narrative': narrative,
                'news_count': 0,
                'hot_count': concept['hot_count'],
                'avg_change_pct': avg_change,
                'keywords': concept['keywords'],
                'stocks': stocks,
                'sample_news': [],
                'stage': '',
                'priority': 0,
            }
    
    # ===== 3. 判断每个叙事的阶段 =====
    print("\n🎯 Step 3: 判断叙事阶段...")
    for narrative, data in all_narratives.items():
        stage, priority = get_narrative_stage(
            data['news_count'],
            data['hot_count'],
            data['avg_change_pct']
        )
        data['stage'] = stage
        data['priority'] = priority
    
    # ===== 4. 按优先级排序（潜伏期优先！）=====
    sorted_narratives = sorted(
        all_narratives.values(),
        key=lambda x: (x['priority'], x['news_count']),
        reverse=True
    )[:top_n]
    
    # ===== 5. 为没有股票的叙事匹配股票 =====
    print("\n🔗 Step 4: 为潜伏期叙事匹配股票...")
    for n in sorted_narratives:
        if not n['stocks'] and n['priority'] >= 50:
            print(f"   -> 为 [{n['narrative']}] 匹配股票...")
            matched_stocks = get_stocks_for_narrative(n['narrative'])
            if matched_stocks:
                n['stocks'] = matched_stocks
                print(f"      找到: {[s['name'] for s in matched_stocks[:3]]}")
            else:
                print(f"      未找到相关股票")
    
    # 输出
    print(f"\n📊 Top {top_n} 叙事 (按买入优先级排序):")
    for i, n in enumerate(sorted_narratives, 1):
        stage_icon = n['stage']
        print(f"   {i}. {n['narrative']} - {stage_icon}")
        print(f"      新闻: {n['news_count']}条, 人气榜: {n['hot_count']}只, 涨幅: {n['avg_change_pct']:.1f}%")
        print(f"      优先级: {n['priority']}/100")
        if n['stocks']:
            print(f"      相关股票: {[s['name'] for s in n['stocks'][:3]]}")
    
    return sorted_narratives


# ==================== 测试 ====================

if __name__ == "__main__":
    print("\n" + "="*60)
    print("叙事发现模块测试")
    print("="*60)
    
    # 模拟新闻
    test_news = [
        "DeepSeek发布新模型，算力需求激增",
        "商业航天迎政策利好，多家公司获订单",
        "固态电池量产在即，宁德时代加速布局",
        "低空经济政策频出，eVTOL概念股大涨",
        "机器人板块异动，人形机器人订单落地",
        "某公司发布年报，净利润增长50%",  # 这是噪音
        "某股票龙虎榜上榜，机构买入2亿",  # 这是噪音
    ]
    
    narratives = discover_top_narratives(test_news)
    
    print("\n" + "="*60)
    print("详细结果:")
    print("="*60)
    for n in narratives:
        print(f"\n{n['narrative']}:")
        print(f"  关键词: {n['keywords']}")
        print(f"  相关股票: {[s['name'] for s in n['stocks'][:3]]}")
        print(f"  相关新闻: {n['sample_news'][:2]}")
