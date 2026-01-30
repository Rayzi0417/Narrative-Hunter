"""
Narrative Hunter: A-Share Narrative Trading System
完整流水线 - 从新闻到交易计划的一键生成

Pipeline: 数据采集 → 叙事发现 → 标的映射 → 技术验证 → 交易计划

Author: Narrative Hunter System
Version: 1.0
"""

import sys
import io
import os
import json
from datetime import datetime
from typing import List, Dict, Tuple

# ==================== 网络代理配置 ====================
# 禁用代理，直连国内财经数据源（东方财富、同花顺等）
os.environ['NO_PROXY'] = '*'
os.environ['no_proxy'] = '*'
# 清除可能存在的代理设置
for key in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
    os.environ.pop(key, None)

# 安全设置 UTF-8 编码
def _safe_utf8_stdout():
    if hasattr(sys.stdout, 'reconfigure'):
        try:
            sys.stdout.reconfigure(encoding='utf-8')
            return
        except:
            pass
    # 如果 reconfigure 不可用，检查 stdout 状态
    if sys.stdout and not getattr(sys.stdout, 'closed', True) and hasattr(sys.stdout, 'buffer'):
        try:
            sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', line_buffering=True)
        except:
            pass

_safe_utf8_stdout()

# 导入各模块
from data_loader import merge_all_sources, get_weighted_contents, get_original_contents, WeightedDoc
from mapper import map_narrative_to_stocks
from narrative_discovery import discover_top_narratives, get_hot_concepts_from_stocks
from module_c_quant import validate_stock, ValidationResult
from module_d_trader import generate_trade_plan, TradePlan, print_daily_report, export_trade_plans_to_markdown

# BERTopic 和向量化
from bertopic import BERTopic
from sentence_transformers import SentenceTransformer
from openai import OpenAI
import torch

# ==================== 配置 ====================

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
TOTAL_CAPITAL = 1_000_000  # 总资金 100万

# 豆包 API 配置
DOUBAO_API_KEY = "96151b42-e4f2-4935-b3c9-8c06d7c142e1"
DOUBAO_BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"
DOUBAO_MODEL_ID = "ep-m-20260116162600-qkpxj"


# ==================== Pipeline 主函数 ====================

def run_full_pipeline(
    enable_llm: bool = True,
    enable_quant: bool = True,
    top_narratives: int = 3,
    top_stocks_per_narrative: int = 3,
) -> Tuple[List[Dict], List[TradePlan]]:
    """
    运行完整的叙事发现流水线
    
    Pipeline 流程:
    1. Module A: 数据采集 + 叙事发现
    2. Module B: 标的映射
    3. Module C: 技术验证
    4. Module D: 交易计划生成
    
    Args:
        enable_llm: 是否启用 LLM 分析
        enable_quant: 是否启用量化验证
        top_narratives: 分析的热点叙事数量
        top_stocks_per_narrative: 每个叙事选取的股票数量
    
    Returns:
        (叙事报告列表, 交易计划列表)
    """
    
    print("\n" + "="*70)
    print("🚀 Narrative Hunter: A股叙事交易系统")
    print("="*70)
    print(f"📅 运行时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"💻 计算设备: {DEVICE.upper()}")
    print(f"💰 模拟资金: ¥{TOTAL_CAPITAL:,}")
    print("="*70)
    
    all_narratives = []
    all_trade_plans = []
    
    # ========== Stage 1: 数据采集 ==========
    print("\n" + "="*50)
    print("📡 Stage 1: 数据采集 (Module A)")
    print("="*50)
    
    df, docs = merge_all_sources()
    
    if not docs:
        print("❌ 数据采集失败，流水线终止")
        return [], []
    
    weighted_contents = get_weighted_contents(docs)
    original_contents = get_original_contents(docs)
    
    # ========== Stage 2: 叙事发现 (新版：基于关键词匹配) ==========
    print("\n" + "="*50)
    print("🔍 Stage 2: 叙事发现 (人气榜 + 新闻)")
    print("="*50)
    
    # 使用新的叙事发现模块：从人气榜 + 新闻中发现真正的叙事
    discovered_narratives = discover_top_narratives(
        news_list=original_contents, 
        top_n=top_narratives
    )
    
    print(f"   ✓ 发现 {len(discovered_narratives)} 个热点叙事")
    
    # ========== Stage 3: 叙事分析 + 标的映射 ==========
    print("\n" + "="*50)
    print("🎯 Stage 3: 叙事分析 + 标的映射 (Module A + B)")
    print("="*50)
    
    # 遍历发现的叙事
    for idx, narrative_data in enumerate(discovered_narratives):
        narrative_name = narrative_data['narrative']
        hot_count = narrative_data.get('hot_count', 0)
        news_count = narrative_data.get('news_count', 0)
        # 使用 priority 作为叙事评分（priority 来自 SIRS-V 阶段判断）
        narrative_score = narrative_data.get('priority', 50)
        keywords = narrative_data.get('keywords', [])
        pre_matched_stocks = narrative_data.get('stocks', [])
        sample_news = narrative_data.get('sample_news', [])
        
        print(f"\n{'─'*50}")
        print(f"🔥 热点叙事: {narrative_name}")
        print(f"   关键词: {', '.join(keywords[:5])}")
        print(f"   热度: 人气榜 {hot_count} 只股票, 新闻 {news_count} 条")
        print(f"   综合热度: {narrative_score}")
        
        if pre_matched_stocks:
            print(f"   人气榜相关股: {[s['name'] for s in pre_matched_stocks[:3]]}")
        
        if sample_news:
            print(f"   相关新闻: {sample_news[0][:50]}...")
        
        # 使用叙事发现模块的阶段判断
        narrative_stage = narrative_data.get('stage', '未知')
        priority = narrative_data.get('priority', 50)
        
        print(f"   阶段: {narrative_stage}")
        print(f"   买入优先级: {priority}/100")
        
        if priority >= 80:
            print(f"   ⭐ 推荐关注！新闻热但股价未动")
        
        # 标的映射：优先使用人气榜预匹配的股票
        print(f"\n   🔗 标的映射...")
        
        candidate_stocks = []
        
        # 方案1：使用人气榜预匹配的股票
        if pre_matched_stocks:
            for stock in pre_matched_stocks[:top_stocks_per_narrative]:
                # 获取股票价格（如果没有，尝试从人气榜获取）
                price = stock.get('price', 0)
                if not price:
                    try:
                        import akshare as ak
                        df_hot = ak.stock_hot_rank_em()
                        code_str = str(stock.get('code', ''))[-6:]
                        match = df_hot[df_hot['代码'].astype(str).str.contains(code_str)]
                        if not match.empty:
                            price = float(match.iloc[0]['最新价'])
                    except:
                        pass
                
                candidate_stocks.append({
                    'code': stock.get('code', '').replace('SH', '').replace('SZ', ''),
                    'name': stock.get('name', ''),
                    'price': price,
                    'change_pct': stock.get('change_pct', 0),
                    'source': '人气榜',
                })
            print(f"      人气榜匹配: {[s['name'] for s in candidate_stocks]}")
        
        # 方案2：如果人气榜没有，尝试 mapper 模块
        if len(candidate_stocks) < top_stocks_per_narrative:
            try:
                mapping_result = map_narrative_to_stocks(narrative_name, top_concepts=2, top_stocks=top_stocks_per_narrative)
                mapper_stocks = mapping_result.get('stocks', [])
                
                for stock in mapper_stocks:
                    if len(candidate_stocks) >= top_stocks_per_narrative:
                        break
                    # 避免重复
                    if not any(s['name'] == stock.get('name') for s in candidate_stocks):
                        candidate_stocks.append(stock)
                
                if mapper_stocks:
                    print(f"      概念板块匹配: {[s.get('name', '') for s in mapper_stocks[:3]]}")
                    
            except Exception as e:
                print(f"      概念映射跳过: {e}")
        
        # 添加叙事信息
        for stock in candidate_stocks:
            stock['narrative_name'] = narrative_name
            stock['narrative_score'] = narrative_score
            stock['narrative_stage'] = narrative_stage
        
        if candidate_stocks:
            print(f"      ✓ 候选标的: {len(candidate_stocks)} 只")
            for s in candidate_stocks[:3]:
                print(f"        - {s.get('code', '')} {s.get('name', '')}: {s.get('change_pct', 0):+.2f}%")
        
        # 保存叙事信息
        narrative_info = {
            'topic_id': idx,
            'keyword_str': ', '.join(keywords[:5]),
            'narrative_name': narrative_name,
            'narrative_score': narrative_score,
            'narrative_stage': narrative_stage,
            'news_count': hot_count + news_count,
            'candidate_stocks': candidate_stocks,
        }
        all_narratives.append(narrative_info)
        
        # ========== Stage 4: 技术验证 (Module C) ==========
        if enable_quant and candidate_stocks:
            print(f"\n   📈 技术验证 (Module C)...")
            
            for stock in candidate_stocks[:top_stocks_per_narrative]:
                code = stock.get('code', '')
                name = stock.get('name', '')
                
                if not code:
                    continue
                
                try:
                    validation = validate_stock(code, name)
                    stock['quant_score'] = validation.score
                    stock['quant_signals'] = []
                    
                    if validation.structure.get('above_ma20'):
                        stock['quant_signals'].append('站上20日均线')
                    if validation.structure.get('is_leader'):
                        stock['quant_signals'].append('板块领涨')
                    if validation.call_auction.get('is_strong_open'):
                        stock['quant_signals'].append('强势高开')
                    if validation.ignition.get('is_ignition'):
                        stock['quant_signals'].append('盘中点火')
                    
                    stock['ma20'] = validation.structure.get('ma20', 0)
                    
                    print(f"        {code} {name}: 量化分 {validation.score}/100")
                    
                except Exception as e:
                    print(f"        {code} 验证失败: {e}")
                    stock['quant_score'] = 30
                    stock['quant_signals'] = []
                    stock['ma20'] = 0
        
        # ========== Stage 5: 交易计划生成 (Module D) ==========
        print(f"\n   📋 生成交易计划 (Module D)...")
        
        for stock in candidate_stocks[:top_stocks_per_narrative]:
            code = stock.get('code', '')
            name = stock.get('name', '')
            price = stock.get('price', 0)
            
            if not code or not price:
                continue
            
            try:
                plan = generate_trade_plan(
                    stock_code=code,
                    stock_name=name,
                    entry_price=float(price),
                    narrative_info={
                        'score': stock.get('narrative_score', 50),
                        'name': stock.get('narrative_name', ''),
                        'stage': stock.get('narrative_stage', ''),
                    },
                    quant_info={
                        'score': stock.get('quant_score', 30),
                        'ma20': stock.get('ma20', 0),
                        'signals': stock.get('quant_signals', []),
                    },
                    total_capital=TOTAL_CAPITAL,
                )
                
                all_trade_plans.append(plan)
                
                if plan.action == "BUY":
                    print(f"        ✅ {code} {name}: {plan.narrative_tier} 建议买入 ¥{plan.proposed_size:,.0f}")
                else:
                    print(f"        ⏳ {code} {name}: 观望")
                    
            except Exception as e:
                print(f"        ❌ {code} 计划生成失败: {e}")
    
    # ========== 最终报告 ==========
    print("\n" + "="*70)
    print("📊 Pipeline 完成！生成最终报告...")
    print("="*70)
    
    # 过滤并排序交易计划
    buy_plans = [p for p in all_trade_plans if p.action == "BUY"]
    buy_plans = sorted(buy_plans, key=lambda x: (x.narrative_score, x.quant_score), reverse=True)
    
    # 去重（同一股票只保留最高分的）
    seen_codes = set()
    unique_plans = []
    for plan in buy_plans:
        if plan.symbol not in seen_codes:
            seen_codes.add(plan.symbol)
            unique_plans.append(plan)
    
    return all_narratives, unique_plans


def analyze_narrative_with_llm(keywords: str, representative_docs: List[str]) -> Dict:
    """使用 LLM 分析叙事"""
    try:
        client = OpenAI(api_key=DOUBAO_API_KEY, base_url=DOUBAO_BASE_URL)
        
        prompt = f"""
        你是华尔街顶级策略分析师。我利用算法从A股新闻中聚类出了一个热点话题。
        
        【关键词】：{keywords}
        【代表性新闻】：
        {representative_docs[:3]}
        
        请按以下 JSON 格式输出分析结果：
        ```json
        {{
            "name": "叙事命名（4-6个字，如'商业航天崛起'）",
            "stage": "SIR阶段（潜伏期/爆发期/休眠期/复燃期）",
            "score": 分数（0-100整数）,
            "brief": "一句话点评"
        }}
        ```
        只输出 JSON，不要有其他内容。
        """
        
        response = client.chat.completions.create(
            model=DOUBAO_MODEL_ID,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3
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
        
    except Exception as e:
        print(f"      LLM 分析失败: {e}")
        return None


def print_final_report(narratives: List[Dict], trade_plans: List[TradePlan]):
    """打印最终报告"""
    print("\n" + "="*70)
    print("📈 Narrative Hunter 每日投资报告")
    print("="*70)
    print(f"📅 日期: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"💰 模拟资金: ¥{TOTAL_CAPITAL:,}")
    
    # 叙事摘要
    print("\n" + "─"*70)
    print("🔥 今日热点叙事")
    print("─"*70)
    
    for i, n in enumerate(narratives, 1):
        stage_emoji = {
            '潜伏期': '🌱',
            '爆发期': '🔥',
            '休眠期': '💤',
            '复燃期': '🌟',
        }.get(n.get('narrative_stage', ''), '📌')
        
        print(f"\n  {i}. {stage_emoji} {n.get('narrative_name', 'N/A')}")
        print(f"     阶段: {n.get('narrative_stage', 'N/A')} | 评分: {n.get('narrative_score', 0)}/100 | 新闻: {n.get('news_count', 0)}条")
    
    # 交易计划
    print("\n" + "─"*70)
    print("💼 交易计划")
    print("─"*70)
    
    if trade_plans:
        total_position = sum(p.proposed_size for p in trade_plans)
        
        for i, plan in enumerate(trade_plans, 1):
            tier_emoji = {'S-Tier': '🏆', 'A-Tier': '🥇', 'B-Tier': '🥈'}.get(plan.narrative_tier, '📌')
            print(f"\n  {i}. {tier_emoji} {plan.symbol} {plan.stock_name} [{plan.narrative_tier}]")
            print(f"     仓位: ¥{plan.proposed_size:,.0f} ({plan.position_pct:.0%})")
            print(f"     入场: ¥{plan.entry_price:.2f} | 止损: ¥{plan.stop_loss_price:.2f} ({plan.stop_loss_pct:+.1f}%)")
            print(f"     目标: ¥{plan.target_price:.2f} | 盈亏比: {plan.risk_reward_ratio:.1f}:1")
            print(f"     理由: {plan.reason[:50]}...")
        
        print(f"\n  📊 计划总仓位: ¥{total_position:,.0f} ({total_position/TOTAL_CAPITAL:.0%})")
    else:
        print("\n  ⏳ 今日无符合条件的买入信号，建议观望")
    
    print("\n" + "="*70)
    print("⚠️ 风险提示: 以上仅为系统建议，不构成投资建议，请自行判断。")
    print("="*70 + "\n")


# ==================== 主程序入口 ====================

if __name__ == "__main__":
    print("\n🚀 启动 Narrative Hunter 完整流水线...\n")
    
    # 运行完整流水线
    narratives, trade_plans = run_full_pipeline(
        enable_llm=True,           # 启用 LLM 分析
        enable_quant=True,         # 启用量化验证
        top_narratives=3,          # 分析前 3 个热点叙事
        top_stocks_per_narrative=3, # 每个叙事选 3 只股票
    )
    
    # 打印最终报告
    print_final_report(narratives, trade_plans)
    
    # 导出交易计划
    if trade_plans:
        export_trade_plans_to_markdown(trade_plans, f"trade_plan_{datetime.now().strftime('%Y%m%d')}.md")
    
    print("✅ Pipeline 运行完成！")
