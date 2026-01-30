"""
Module B v2.0: The Mapper (LLM Chain-of-Thought 概念映射)
使用 CoT 推理将叙事转化为精准股票池

Based on Master Plan 2.3: LLM Concept Mapping
Logic: News -> Identify Core Technology -> Identify Supply Chain -> Match A-Share Companies

Author: Narrative Hunter System
Version: 2.0
"""

import sys
import io
import os
import json
import akshare as ak
import pandas as pd
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from openai import OpenAI
from datetime import datetime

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

# ==================== API 配置 ====================
DOUBAO_API_KEY = "96151b42-e4f2-4935-b3c9-8c06d7c142e1"
DOUBAO_BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"
DOUBAO_MODEL_ID = "ep-m-20260116162600-qkpxj"

# ==================== 数据结构 ====================

@dataclass
class MappingResult:
    """CoT 映射结果"""
    narrative: str                    # 原始叙事
    core_technology: str              # 核心技术
    supply_chain: List[str]           # 供应链环节
    concept_boards: List[str]         # 匹配的概念板块
    candidate_stocks: List[Dict]      # 候选股票池
    reasoning: str                    # 推理过程
    confidence: float                 # 置信度 0-1


# ==================== CoT Prompt 模板 ====================

COT_SYSTEM_PROMPT = """你是一位专业的 A 股行业研究员，精通产业链分析和概念板块映射。
你的任务是通过 Chain-of-Thought (思维链) 推理，将新闻/叙事映射到具体的 A 股标的。

你必须严格按照以下逻辑链进行推理：
1. 【新闻解读】：提取新闻的核心信息
2. 【核心技术】：识别涉及的核心技术/产品
3. 【供应链分析】：分析完整的产业链（上游材料 → 中游制造 → 下游应用）
4. 【概念板块】：匹配对应的 A 股概念板块名称
5. 【龙头标的】：列出最受益的 A 股公司（必须是真实存在的上市公司）

【重要规则】：
- 不要编造股票代码，只输出你确定存在的公司名称
- 优先考虑市值 50-300 亿的标的（弹性更大）
- 排除 ST 股票
- 关注"卡脖子"环节和稀缺性标的
"""

COT_USER_PROMPT_TEMPLATE = """请对以下新闻/叙事进行 Chain-of-Thought 分析，找出最受益的 A 股标的。

【新闻/叙事】：
{narrative_text}

请按以下 JSON 格式输出你的分析结果：
```json
{{
    "reasoning": "你的完整推理过程（包括1-5步的思考）",
    "core_technology": "核心技术/产品名称",
    "supply_chain": ["上游环节1", "中游环节2", "下游环节3"],
    "concept_boards": ["概念板块1", "概念板块2", "概念板块3"],
    "beneficiary_companies": [
        {{"name": "公司名称1", "reason": "受益逻辑", "position": "产业链位置"}},
        {{"name": "公司名称2", "reason": "受益逻辑", "position": "产业链位置"}},
        {{"name": "公司名称3", "reason": "受益逻辑", "position": "产业链位置"}}
    ],
    "confidence": 0.85
}}
```

只输出 JSON，不要有其他内容。"""


# ==================== LLM 调用函数 ====================

def call_llm_cot(narrative_text: str) -> Dict:
    """
    调用 LLM 进行 Chain-of-Thought 推理
    
    Args:
        narrative_text: 新闻/叙事文本
    
    Returns:
        LLM 返回的结构化分析结果
    """
    print("🤖 正在进行 Chain-of-Thought 推理...")
    
    client = OpenAI(api_key=DOUBAO_API_KEY, base_url=DOUBAO_BASE_URL)
    
    try:
        response = client.chat.completions.create(
            model=DOUBAO_MODEL_ID,
            messages=[
                {"role": "system", "content": COT_SYSTEM_PROMPT},
                {"role": "user", "content": COT_USER_PROMPT_TEMPLATE.format(narrative_text=narrative_text)}
            ],
            temperature=0.3,  # 低温度确保推理稳定性
        )
        
        content = response.choices[0].message.content
        
        # 解析 JSON
        # 尝试提取 JSON 块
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
        
        result = json.loads(json_str)
        print("   ✓ CoT 推理完成")
        return result
        
    except json.JSONDecodeError as e:
        print(f"   ❌ JSON 解析失败: {e}")
        print(f"   原始输出: {content[:500]}...")
        return None
    except Exception as e:
        print(f"   ❌ LLM 调用失败: {e}")
        return None


# ==================== 股票验证函数 ====================

def verify_stock_exists(company_name: str) -> Optional[Dict]:
    """
    验证公司是否真实存在于 A 股市场
    
    Args:
        company_name: 公司名称
    
    Returns:
        股票信息 or None
    """
    try:
        # 获取 A 股实时行情
        df = ak.stock_zh_a_spot_em()
        
        # 模糊匹配公司名称
        matches = df[df['名称'].str.contains(company_name, na=False)]
        
        if len(matches) > 0:
            row = matches.iloc[0]
            return {
                'code': row['代码'],
                'name': row['名称'],
                'price': row['最新价'],
                'change_pct': row['涨跌幅'],
                'market_cap': row.get('总市值', 0),
                'verified': True,
            }
        
        return None
        
    except Exception as e:
        print(f"   ⚠️ 验证失败 {company_name}: {e}")
        return None


def get_concept_board_stocks(concept_name: str) -> List[Dict]:
    """
    获取概念板块的成分股（动态知识库）
    
    Args:
        concept_name: 概念板块名称
    
    Returns:
        成分股列表
    """
    try:
        df = ak.stock_board_concept_cons_em(symbol=concept_name)
        if df is not None and len(df) > 0:
            stocks = []
            for _, row in df.head(20).iterrows():  # 取前20只
                stocks.append({
                    'code': row.get('代码', ''),
                    'name': row.get('名称', ''),
                    'price': row.get('最新价', 0),
                    'change_pct': row.get('涨跌幅', 0),
                })
            return stocks
    except:
        pass
    return []


def filter_by_market_cap(stocks: List[Dict], min_cap: float = 50, max_cap: float = 300) -> List[Dict]:
    """
    按市值过滤（单位：亿元）
    Master Plan 要求：50-300亿
    """
    filtered = []
    for stock in stocks:
        market_cap = stock.get('market_cap', 0)
        if market_cap:
            cap_in_billion = market_cap / 1e8  # 转换为亿元
            if min_cap <= cap_in_billion <= max_cap:
                filtered.append(stock)
    return filtered if filtered else stocks  # 如果过滤后为空，返回原列表


# ==================== 核心映射函数 ====================

def map_narrative_to_stocks(narrative_text: str, verify_stocks: bool = True) -> MappingResult:
    """
    使用 Chain-of-Thought 推理将叙事映射到股票
    
    这是 Module B v2.0 的核心函数，实现：
    News -> Core Technology -> Supply Chain -> A-Share Companies
    
    Args:
        narrative_text: 新闻/叙事文本
        verify_stocks: 是否验证股票真实存在
    
    Returns:
        MappingResult 对象
    """
    print(f"\n{'='*60}")
    print(f"🔗 Module B: Chain-of-Thought 概念映射")
    print(f"{'='*60}")
    print(f"📰 输入叙事: {narrative_text[:100]}...")
    
    # Step 1: LLM CoT 推理
    llm_result = call_llm_cot(narrative_text)
    
    if not llm_result:
        return MappingResult(
            narrative=narrative_text,
            core_technology="",
            supply_chain=[],
            concept_boards=[],
            candidate_stocks=[],
            reasoning="LLM 推理失败",
            confidence=0.0,
        )
    
    # Step 2: 提取推理结果
    core_tech = llm_result.get('core_technology', '')
    supply_chain = llm_result.get('supply_chain', [])
    concept_boards = llm_result.get('concept_boards', [])
    beneficiaries = llm_result.get('beneficiary_companies', [])
    reasoning = llm_result.get('reasoning', '')
    confidence = llm_result.get('confidence', 0.5)
    
    print(f"\n📊 推理结果:")
    print(f"   核心技术: {core_tech}")
    print(f"   供应链: {' → '.join(supply_chain)}")
    print(f"   概念板块: {', '.join(concept_boards)}")
    
    # Step 3: 验证并获取股票详情
    candidate_stocks = []
    
    if verify_stocks:
        print(f"\n🔍 验证候选标的...")
        
        # 3.1 验证 LLM 推荐的公司
        for company in beneficiaries:
            company_name = company.get('name', '')
            if not company_name:
                continue
                
            stock_info = verify_stock_exists(company_name)
            if stock_info:
                stock_info['reason'] = company.get('reason', '')
                stock_info['position'] = company.get('position', '')
                stock_info['source'] = 'LLM_CoT'
                candidate_stocks.append(stock_info)
                print(f"   ✓ 验证通过: {stock_info['code']} {stock_info['name']}")
            else:
                print(f"   ✗ 未找到: {company_name}")
        
        # 3.2 从概念板块补充候选
        if len(candidate_stocks) < 5:
            print(f"\n   -> 从概念板块补充候选...")
            for board in concept_boards[:2]:  # 取前2个板块
                board_stocks = get_concept_board_stocks(board)
                for stock in board_stocks[:3]:  # 每个板块取前3只
                    # 避免重复
                    if not any(s['code'] == stock['code'] for s in candidate_stocks):
                        stock['source'] = f'Board:{board}'
                        stock['reason'] = f'{board}板块成分股'
                        candidate_stocks.append(stock)
    
    else:
        # 不验证，直接使用 LLM 结果
        for company in beneficiaries:
            candidate_stocks.append({
                'name': company.get('name', ''),
                'reason': company.get('reason', ''),
                'position': company.get('position', ''),
                'source': 'LLM_CoT',
                'verified': False,
            })
    
    # Step 4: 按涨跌幅排序
    candidate_stocks = sorted(
        candidate_stocks, 
        key=lambda x: x.get('change_pct', 0), 
        reverse=True
    )
    
    result = MappingResult(
        narrative=narrative_text,
        core_technology=core_tech,
        supply_chain=supply_chain,
        concept_boards=concept_boards,
        candidate_stocks=candidate_stocks,
        reasoning=reasoning,
        confidence=confidence,
    )
    
    return result


def print_mapping_result(result: MappingResult):
    """打印映射结果报告"""
    print(f"\n{'='*60}")
    print(f"📋 Chain-of-Thought 映射报告")
    print(f"{'='*60}")
    
    print(f"\n🎯 叙事: {result.narrative[:80]}...")
    print(f"\n💡 核心技术: {result.core_technology}")
    print(f"\n🔗 供应链分析:")
    for i, node in enumerate(result.supply_chain, 1):
        arrow = " → " if i < len(result.supply_chain) else ""
        print(f"   {i}. {node}{arrow}", end="")
    print()
    
    print(f"\n🏷️ 匹配概念板块: {', '.join(result.concept_boards)}")
    
    print(f"\n🏆 候选股票池 (Top 5):")
    for i, stock in enumerate(result.candidate_stocks[:5], 1):
        name = stock.get('name', 'N/A')
        code = stock.get('code', '')
        change = stock.get('change_pct', 0)
        reason = stock.get('reason', '')[:30]
        source = stock.get('source', '')
        
        change_str = f"+{change:.2f}%" if change >= 0 else f"{change:.2f}%"
        print(f"   {i}. {code} {name}: {change_str}")
        print(f"      受益逻辑: {reason}")
        print(f"      来源: {source}")
    
    print(f"\n📊 推理置信度: {result.confidence:.0%}")
    
    print(f"\n💭 推理过程:")
    print(f"   {result.reasoning[:300]}...")
    
    print(f"{'='*60}")


# ==================== 批量映射函数 ====================

def batch_map_narratives(narratives: List[str]) -> List[MappingResult]:
    """
    批量映射多个叙事
    
    Args:
        narratives: 叙事列表
    
    Returns:
        映射结果列表
    """
    results = []
    for i, narrative in enumerate(narratives, 1):
        print(f"\n[{i}/{len(narratives)}] 处理叙事...")
        result = map_narrative_to_stocks(narrative)
        results.append(result)
    return results


# ==================== 测试代码 ====================

if __name__ == "__main__":
    # 测试用例
    test_narratives = [
        "马斯克宣布特斯拉将在中国推出全自动驾驶FSD功能，预计下月获批。这将是FSD首次进入中国市场。",
        "固态电池技术取得重大突破，宁德时代宣布2026年量产全固态电池，能量密度突破500Wh/kg。",
        "商业航天迎来政策利好，国务院发布意见支持民营企业参与卫星互联网建设，SpaceX星链模式有望在中国复制。",
    ]
    
    for narrative in test_narratives:
        result = map_narrative_to_stocks(narrative)
        print_mapping_result(result)
        print("\n" + "="*80 + "\n")
