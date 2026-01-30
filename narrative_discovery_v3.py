"""
叙事发现模块 v3.0 - LLM Chain-of-Thought 技术拆解版

核心改进（基于 Gemini 研究三）：
1. 不依赖预定义关键词，LLM 直接从新闻中发现叙事
2. 使用 CoT 技术拆解：新闻 → 核心技术 → 产业链 → 受益标的
3. 叙事聚合：将相似新闻聚合为同一叙事主题
4. 叙事评分：基于新闻数量、政策相关性、产业链完整度

Author: Narrative Hunter System
Version: 3.0
"""

import network_config

import sys
import io
import json
import akshare as ak
import pandas as pd
from typing import List, Dict, Tuple, Optional
from datetime import datetime
from dataclasses import dataclass, field
from collections import Counter, defaultdict
from openai import OpenAI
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


# ==================== API 配置 ====================
DOUBAO_API_KEY = "96151b42-e4f2-4935-b3c9-8c06d7c142e1"
DOUBAO_BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"
DOUBAO_MODEL_ID = "ep-m-20260116162600-qkpxj"


# ==================== 政策加权关键词（2026新质生产力） ====================
POLICY_KEYWORDS = {
    # 高权重政策词（新质生产力核心）
    '新质生产力': 2.0,
    '十五五': 2.0,
    '国务院': 1.8,
    '工信部': 1.5,
    '发改委': 1.5,
    '科技部': 1.3,
    
    # 战略方向
    '低空经济': 1.5,
    '商业航天': 1.5,
    '人形机器人': 1.5,
    '量子计算': 1.5,
    '脑机接口': 1.5,
    '合成生物': 1.5,
    '可控核聚变': 1.5,
    
    # 技术突破
    '首发': 1.3,
    '突破': 1.3,
    '首次': 1.3,
    '创纪录': 1.3,
    '全球领先': 1.3,
    '国产替代': 1.3,
    '卡脖子': 1.3,
}


# ==================== 数据结构 ====================

@dataclass
class DiscoveredNarrative:
    """发现的叙事"""
    id: str                              # 唯一标识
    name: str                            # 叙事名称
    core_technology: str                 # 核心技术
    supply_chain: List[str]              # 产业链环节
    related_news: List[str]              # 相关新闻标题
    candidate_stocks: List[Dict]         # 候选股票
    score: float                         # 叙事评分 (0-100)
    stage: str                           # SIRS-V 阶段
    policy_multiplier: float             # 政策乘数
    reasoning: str                       # LLM 推理过程
    created_at: datetime = field(default_factory=datetime.now)


# ==================== LLM Prompt 模板 ====================

# 叙事识别 Prompt（第一阶段：从新闻批量识别叙事）
NARRATIVE_DISCOVERY_PROMPT = """你是一位专业的A股市场分析师，精通"新质生产力"产业链和游资炒作逻辑。

你的任务是从以下新闻列表中识别出值得关注的投资叙事（主题/概念）。

【分析原则】
1. 寻找"新增量"：新技术突破、新政策发布、新需求爆发
2. 关注"产业链传导"：一个技术突破会带动哪些上下游
3. 过滤噪音：忽略公司公告、财报披露、个股涨跌等非叙事信息
4. 政策敏感：国务院/工信部/发改委相关的权重更高

【新闻列表】
{news_list}

请识别其中的投资叙事，输出 JSON 格式：
```json
{{
    "narratives": [
        {{
            "name": "叙事名称（4-8字，如'低空经济爆发'）",
            "core_technology": "核心技术/产品",
            "why_important": "为什么值得关注（一句话）",
            "related_news_indices": [0, 2, 5],
            "supply_chain": ["上游环节", "中游环节", "下游环节"],
            "potential_stocks_logic": "受益股票的逻辑（如：碳纤维供应商、空管系统厂商）",
            "confidence": 0.85
        }}
    ],
    "noise_indices": [1, 3, 4]
}}
```

注意：
- narratives 数量不超过 5 个
- 同类新闻聚合为一个叙事
- confidence < 0.5 的不要输出"""


# 股票映射 Prompt（第二阶段：将叙事映射到具体股票）
STOCK_MAPPING_PROMPT = """你是一位A股行业研究员，需要将投资叙事映射到具体的上市公司。

【叙事信息】
- 名称：{narrative_name}
- 核心技术：{core_technology}
- 产业链：{supply_chain}
- 受益逻辑：{stock_logic}

请推荐最受益的A股公司，输出 JSON：
```json
{{
    "stocks": [
        {{
            "name": "公司名称（必须是真实上市公司）",
            "position": "产业链位置",
            "reason": "受益逻辑",
            "pure_play": true,
            "market_cap_range": "50-300亿"
        }}
    ]
}}
```

【重要规则】
- 只输出你确定真实存在的A股上市公司
- 优先推荐"纯正标的"（该业务收入占比高）
- 优先推荐中小市值（50-300亿，弹性更大）
- 排除 ST 股票
- 最多推荐 5 只"""


# ==================== LLM 调用函数 ====================

def call_llm(system_prompt: str, user_prompt: str, temperature: float = 0.3) -> Optional[Dict]:
    """调用 LLM 并解析 JSON 响应"""
    try:
        client = OpenAI(api_key=DOUBAO_API_KEY, base_url=DOUBAO_BASE_URL)
        
        response = client.chat.completions.create(
            model=DOUBAO_MODEL_ID,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=temperature,
        )
        
        content = response.choices[0].message.content
        
        # 解析 JSON
        if "```json" in content:
            json_start = content.find("```json") + 7
            json_end = content.find("```", json_start)
            json_str = content[json_start:json_end].strip()
        elif "```" in content:
            json_start = content.find("```") + 3
            json_end = content.find("```", json_start)
            json_str = content[json_start:json_end].strip()
        else:
            json_str = content.strip()
        
        return json.loads(json_str)
        
    except json.JSONDecodeError as e:
        logger.error(f"JSON 解析失败: {e}")
        return None
    except Exception as e:
        logger.error(f"LLM 调用失败: {e}")
        return None


# ==================== 政策权重计算 ====================

def calculate_policy_multiplier(text: str) -> float:
    """计算政策乘数"""
    multiplier = 1.0
    for keyword, weight in POLICY_KEYWORDS.items():
        if keyword in text:
            multiplier = max(multiplier, weight)
    return multiplier


# ==================== 核心发现函数 ====================

def discover_narratives_from_news(news_list: List[str], max_narratives: int = 5) -> List[DiscoveredNarrative]:
    """
    从新闻列表中发现叙事（核心函数）
    
    这是 v3.0 的核心改进：使用 LLM 直接从新闻中识别叙事，
    而不是依赖预定义的关键词库。
    
    Args:
        news_list: 新闻标题列表
        max_narratives: 最大返回叙事数量
    
    Returns:
        发现的叙事列表
    """
    if not news_list:
        logger.warning("新闻列表为空")
        return []
    
    print(f"\n{'='*60}")
    print(f"🔍 叙事发现 v3.0 - LLM Chain-of-Thought")
    print(f"{'='*60}")
    print(f"📰 输入新闻数量: {len(news_list)}")
    
    # ===== 第一阶段：LLM 识别叙事 =====
    print("\n📝 Step 1: LLM 分析新闻，识别叙事...")
    
    # 构建新闻列表文本
    news_text = "\n".join([f"[{i}] {news}" for i, news in enumerate(news_list[:30])])  # 限制30条
    
    prompt = NARRATIVE_DISCOVERY_PROMPT.format(news_list=news_text)
    
    result = call_llm(
        system_prompt="你是专业的A股市场分析师",
        user_prompt=prompt
    )
    
    if not result or 'narratives' not in result:
        print("   ❌ LLM 分析失败，回退到关键词匹配")
        return _fallback_keyword_discovery(news_list)
    
    narratives_data = result['narratives']
    print(f"   ✓ 识别到 {len(narratives_data)} 个叙事")
    
    # ===== 第二阶段：为每个叙事映射股票 =====
    print("\n🔗 Step 2: 为叙事映射受益股票...")
    
    discovered_narratives = []
    
    for i, narr_data in enumerate(narratives_data[:max_narratives]):
        name = narr_data.get('name', f'叙事{i+1}')
        print(f"\n   [{i+1}] {name}")
        
        # 计算政策乘数
        policy_mult = 1.0
        for news_idx in narr_data.get('related_news_indices', []):
            if news_idx < len(news_list):
                policy_mult = max(policy_mult, calculate_policy_multiplier(news_list[news_idx]))
        
        # 调用 LLM 映射股票
        stocks = _map_narrative_to_stocks(
            narrative_name=name,
            core_technology=narr_data.get('core_technology', ''),
            supply_chain=narr_data.get('supply_chain', []),
            stock_logic=narr_data.get('potential_stocks_logic', '')
        )
        
        # 验证股票真实存在
        verified_stocks = _verify_stocks(stocks)
        
        print(f"       核心技术: {narr_data.get('core_technology', 'N/A')}")
        print(f"       政策乘数: {policy_mult:.1f}x")
        print(f"       候选股票: {[s['name'] for s in verified_stocks[:3]]}")
        
        # 判断 SIRS-V 阶段（需要先计算，因为评分依赖涨幅）
        stage_info = _determine_stage(
            news_count=len(narr_data.get('related_news_indices', [])),
            verified_stocks=verified_stocks
        )
        
        # 计算叙事评分（加入涨幅因子）
        score = _calculate_narrative_score(
            news_count=len(narr_data.get('related_news_indices', [])),
            confidence=narr_data.get('confidence', 0.5),
            policy_multiplier=policy_mult,
            stock_count=len(verified_stocks),
            avg_change=stage_info['avg_change']
        )
        
        # 打印 SIRS-V 详情
        print(f"       SIRS-V: β={stage_info['beta']:.2f}, γ={stage_info['gamma']:.2f}, R0={stage_info['R0']:.1f}")
        print(f"       阶段: {stage_info['stage']} | 建议: {stage_info['action']}")
        
        # 收集相关新闻
        related_news = []
        for idx in narr_data.get('related_news_indices', []):
            if idx < len(news_list):
                related_news.append(news_list[idx])
        
        narrative = DiscoveredNarrative(
            id=f"narr_{datetime.now().strftime('%Y%m%d%H%M%S')}_{i}",
            name=name,
            core_technology=narr_data.get('core_technology', ''),
            supply_chain=narr_data.get('supply_chain', []),
            related_news=related_news,
            candidate_stocks=verified_stocks,
            score=score,
            stage=stage_info['stage'],  # 提取阶段名称
            policy_multiplier=policy_mult,
            reasoning=stage_info['description']  # 使用阶段描述作为推理
        )
        
        discovered_narratives.append(narrative)
    
    # 按评分排序
    discovered_narratives.sort(key=lambda x: x.score, reverse=True)
    
    # ===== 输出总结 =====
    print(f"\n{'='*60}")
    print(f"📊 SIRS-V 叙事发现总结")
    print(f"{'='*60}")
    
    # 阶段图标和操作建议
    stage_config = {
        '潜伏期': ('🌱', '观察', '灰色'),
        '早期扩散': ('📈', '★买入★', '绿色'),
        '爆发期': ('🔥', '持有/减仓', '橙色'),
        '爆发顶部': ('🔴', '★卖出★', '红色'),
        '休眠期': ('😴', '等待二波', '蓝色'),
        '衰退期': ('📉', '回避', '灰色'),
    }
    
    for i, narr in enumerate(discovered_narratives, 1):
        icon, action, _ = stage_config.get(narr.stage, ('❓', '未知', '灰色'))
        print(f"\n  {i}. {narr.name}")
        print(f"     阶段: {icon} {narr.stage} → {action}")
        print(f"     评分: {narr.score:.0f}/100 | 政策乘数: {narr.policy_multiplier:.1f}x")
        print(f"     核心技术: {narr.core_technology}")
        print(f"     候选股票: {[s['name'] for s in narr.candidate_stocks[:3]]}")
        print(f"     {narr.reasoning}")
    
    return discovered_narratives


def _map_narrative_to_stocks(narrative_name: str, core_technology: str, 
                              supply_chain: List[str], stock_logic: str) -> List[Dict]:
    """使用 LLM 将叙事映射到股票"""
    prompt = STOCK_MAPPING_PROMPT.format(
        narrative_name=narrative_name,
        core_technology=core_technology,
        supply_chain=', '.join(supply_chain),
        stock_logic=stock_logic
    )
    
    result = call_llm(
        system_prompt="你是专业的A股行业研究员",
        user_prompt=prompt
    )
    
    if result and 'stocks' in result:
        return result['stocks']
    return []


def _verify_stocks(stocks: List[Dict]) -> List[Dict]:
    """验证股票是否真实存在并获取实时数据"""
    verified = []
    
    # 获取多个数据源
    all_stocks_data = {}  # {名称: {代码, 最新价, 涨跌幅}}
    
    # 1. 尝试获取热门榜（有实时行情）
    try:
        df_hot = ak.stock_hot_rank_em()
        df_hot.columns = ['排名', '代码', '名称', '最新价', '涨跌额', '涨跌幅']
        for _, row in df_hot.iterrows():
            all_stocks_data[row['名称']] = {
                'code': str(row['代码']),
                'price': float(row['最新价']) if pd.notna(row['最新价']) else 0,
                'change_pct': float(row['涨跌幅']) if pd.notna(row['涨跌幅']) else 0
            }
        print(f"   ✓ 热门榜股票: {len(all_stocks_data)}")
    except Exception as e:
        print(f"   ⚠️ 热门榜获取失败: {e}")
    
    # 2. 获取全A股列表（用于代码查询）
    try:
        df_all = ak.stock_info_a_code_name()
        for _, row in df_all.iterrows():
            name = row.get('name', '')
            code = str(row.get('code', ''))
            if name and name not in all_stocks_data:
                all_stocks_data[name] = {
                    'code': code,
                    'price': 0,
                    'change_pct': 0
                }
        print(f"   ✓ A股总数: {len(all_stocks_data)}")
    except Exception as e:
        print(f"   ⚠️ A股列表获取失败: {e}")
    
    for stock in stocks:
        name = stock.get('name', '')
        if not name:
            continue
        
        # 尝试精确匹配和模糊匹配
        found = False
        matched_data = None
        
        # 精确匹配
        if name in all_stocks_data:
            matched_data = all_stocks_data[name]
            found = True
        else:
            # 模糊匹配（去除后缀如-UW, -W等）
            clean_name = name.replace('-UW', '').replace('-W', '').replace('-U', '')
            for stock_name, data in all_stocks_data.items():
                clean_stock_name = stock_name.replace('-UW', '').replace('-W', '').replace('-U', '')
                if clean_name in clean_stock_name or clean_stock_name in clean_name:
                    matched_data = data
                    matched_data['name'] = stock_name  # 使用正确的名称
                    found = True
                    break
        
        if found and matched_data:
            verified.append({
                'code': matched_data.get('code', ''),
                'name': matched_data.get('name', name),
                'price': matched_data.get('price', 0),
                'change_pct': matched_data.get('change_pct', 0),
                'position': stock.get('position', ''),
                'reason': stock.get('reason', ''),
                'verified': True
            })
        else:
            # 未验证但保留
            verified.append({
                'code': '',
                'name': name,
                'price': 0,
                'change_pct': 0,
                'position': stock.get('position', ''),
                'reason': stock.get('reason', ''),
                'verified': False
            })
    
    return verified


def _calculate_narrative_score(news_count: int, confidence: float, 
                                policy_multiplier: float, stock_count: int,
                                avg_change: float = 0) -> float:
    """
    计算叙事综合评分 (SIRS-V 模型)
    
    评分公式（基于 Gemini 研究）：
    N_score = w1*I_norm + w2*(dI/dt) + w3*V_tag
    
    简化实现：
    - 热度因子 (新闻数量代理)
    - 动量因子 (股票涨幅代理 dI/dt)
    - 政策因子 (V_tag)
    - LLM 置信度 (逻辑完整度)
    """
    # 热度因子 (0-30) - 代表 I (感染资金规模)
    heat_score = min(news_count * 8, 30)
    
    # 动量因子 (0-25) - 代表 dI/dt (感染速度)
    # 涨幅越大，动量越强，但过大则意味着已经爆发
    if avg_change <= 0:
        momentum_score = 5  # 未启动，低分但有潜力
    elif avg_change <= 3:
        momentum_score = 15  # 刚启动，高分
    elif avg_change <= 7:
        momentum_score = 25  # 加速中，最高分
    elif avg_change <= 15:
        momentum_score = 15  # 可能到顶，降低
    else:
        momentum_score = 5   # 已爆发，风险高
    
    # 政策乘数因子 (0-25) - V_tag
    policy_score = (policy_multiplier - 1) * 25
    
    # LLM 置信度 (0-20) - 逻辑链完整度
    confidence_score = confidence * 20
    
    total = heat_score + momentum_score + policy_score + confidence_score
    return min(total, 100)


def _determine_stage(news_count: int, verified_stocks: List[Dict]) -> Dict:
    """
    判断 SIRS-V 阶段 (基于 Gemini 研究一)
    
    返回:
        {
            'stage': 阶段名称,
            'action': 建议操作,
            'beta': 感染率估计,
            'gamma': 康复率估计,
            'description': 阶段描述
        }
    """
    # 计算平均涨幅（代理指标）
    avg_change = 0
    max_change = 0
    if verified_stocks:
        changes = [s.get('change_pct', 0) for s in verified_stocks if s.get('change_pct', 0)]
        if changes:
            avg_change = sum(changes) / len(changes)
            max_change = max(changes)
    
    # 估算 SIRS-V 参数
    # β (感染率) ∝ 新闻数量 × 涨幅动量
    beta = min(news_count * 0.1 + avg_change * 0.05, 1.0)
    
    # γ (康复率) ∝ 涨幅过大时增加（获利盘抛压）
    if avg_change > 10:
        gamma = 0.3 + (avg_change - 10) * 0.02
    else:
        gamma = 0.1
    
    # 基本再生数 R0 = β / γ
    R0 = beta / gamma if gamma > 0 else 10
    
    # SIRS-V 状态判断
    if news_count <= 2 and avg_change < 2:
        stage = '潜伏期'
        action = '观察'
        desc = '叙事刚出现，热度低，股价未动。观察是否有政策/技术催化。'
    
    elif news_count <= 5 and avg_change < 5 and R0 > 1:
        stage = '早期扩散'
        action = '★买入★'
        desc = f'热度上升(β={beta:.2f})，股价刚启动，R0={R0:.1f}>1，盈亏比最佳！'
    
    elif avg_change >= 5 and avg_change < 15 and news_count > 3:
        stage = '爆发期'
        action = '持有/减仓'
        desc = f'全网热议，股价快速上涨。注意：γ={gamma:.2f}正在上升，随时可能见顶。'
    
    elif avg_change >= 15 or (news_count > 10 and avg_change > 10):
        stage = '爆发顶部'
        action = '★卖出★'
        desc = f'涨幅过大(avg={avg_change:.1f}%)，γ>β，获利盘大量涌出，立即止盈！'
    
    elif news_count > 3 and avg_change < 3 and avg_change > -5:
        stage = '休眠期'
        action = '等待二波'
        desc = '热度下降但未消失，缩量横盘。若有新催化剂，可能启动第二波。'
    
    else:
        stage = '衰退期'
        action = '回避'
        desc = '资金大量离场，叙事破裂。'
    
    return {
        'stage': stage,
        'action': action,
        'beta': beta,
        'gamma': gamma,
        'R0': R0,
        'avg_change': avg_change,
        'description': desc
    }


def _fallback_keyword_discovery(news_list: List[str]) -> List[DiscoveredNarrative]:
    """回退到关键词匹配（当 LLM 失败时）"""
    print("   ⚠️ 使用关键词匹配回退方案")
    # 这里可以调用旧版的关键词匹配逻辑
    return []


# ==================== 便捷入口函数 ====================

def discover_narratives_v3(news_list: List[str] = None, 
                           fetch_news: bool = True,
                           max_narratives: int = 5) -> List[DiscoveredNarrative]:
    """
    叙事发现 v3.0 主入口
    
    Args:
        news_list: 新闻列表（如果为空，自动获取）
        fetch_news: 是否自动获取新闻
        max_narratives: 最大返回叙事数量
    
    Returns:
        发现的叙事列表
    """
    if news_list is None and fetch_news:
        news_list = _fetch_latest_news()
    
    if not news_list:
        print("❌ 无法获取新闻数据")
        return []
    
    return discover_narratives_from_news(news_list, max_narratives)


def _fetch_latest_news() -> List[str]:
    """获取最新新闻"""
    news_list = []
    
    try:
        # 财联社快讯
        print("📡 获取财联社快讯...")
        df_cls = ak.stock_info_global_cls()
        if df_cls is not None and len(df_cls) > 0:
            for _, row in df_cls.head(30).iterrows():
                content = row.get('content', '') or row.get('title', '')
                if content and len(content) > 10:
                    news_list.append(content)
        print(f"   ✓ 获取 {len(news_list)} 条")
    except Exception as e:
        print(f"   ⚠️ 财联社获取失败: {e}")
    
    try:
        # 东方财富新闻
        print("📡 获取东方财富新闻...")
        df_em = ak.stock_info_global_em()
        if df_em is not None and len(df_em) > 0:
            for _, row in df_em.head(20).iterrows():
                content = row.get('摘要', '') or row.get('标题', '')
                if content and len(content) > 10 and content not in news_list:
                    news_list.append(content)
        print(f"   ✓ 总计 {len(news_list)} 条")
    except Exception as e:
        print(f"   ⚠️ 东方财富获取失败: {e}")
    
    return news_list


# ==================== 测试入口 ====================

if __name__ == "__main__":
    print("\n" + "="*70)
    print("🚀 叙事发现 v3.0 - LLM Chain-of-Thought 技术拆解")
    print("="*70)
    
    # 测试新闻
    test_news = [
        "OpenAI发布Sora视频生成模型，支持60秒高质量视频生成",
        "工信部发布低空经济发展指导意见，eVTOL产业迎来政策风口",
        "英伟达发布新一代AI芯片，算力提升10倍",
        "某公司发布2025年业绩预告，净利润同比增长50%",
        "商业航天再迎突破，星链竞品计划2026年发射首批卫星",
        "人形机器人灵巧手技术取得重大突破，空心杯电机需求爆发",
        "央行宣布降准0.5个百分点，释放长期流动性约1万亿",
        "国产固态电池量产在即，续航突破1000公里",
        "美联储暗示2026年可能降息，全球风险资产上涨",
        "DeepSeek发布新版大模型，推理能力超越GPT-4"
    ]
    
    narratives = discover_narratives_from_news(test_news)
    
    print("\n\n" + "="*70)
    print("📋 最终输出")
    print("="*70)
    for narr in narratives:
        print(f"\n叙事: {narr.name}")
        print(f"  阶段: {narr.stage}")
        print(f"  评分: {narr.score:.0f}")
        print(f"  核心技术: {narr.core_technology}")
        print(f"  产业链: {' → '.join(narr.supply_chain)}")
        print(f"  候选股票: {[s['name'] for s in narr.candidate_stocks]}")
