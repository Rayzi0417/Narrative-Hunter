"""
按叙事分组的可视化报告生成器
每个叙事独立展示，包含完整指标分析
"""
import sys
sys.stdout.reconfigure(encoding='utf-8')

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, List
import webbrowser

def generate_narrative_report(results: Dict, output_path: str = None) -> str:
    """生成按叙事分组的HTML报告"""
    
    trade_date = results.get('trade_date', datetime.now().strftime('%Y%m%d'))
    analysis_time = results.get('analysis_time', datetime.now().isoformat())
    narratives = results.get('narratives', {})
    market_overview = results.get('market_overview', {})
    lhasa_analysis = results.get('lhasa_analysis', {})
    famous_traders = results.get('famous_traders', [])
    
    # 格式化日期显示
    date_display = f"{trade_date[:4]}-{trade_date[4:6]}-{trade_date[6:]}"
    time_display = analysis_time.split('T')[1][:8] if 'T' in analysis_time else analysis_time
    
    html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Narrative Hunter 实时分析 - {date_display}</title>
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+SC:wght@300;400;500;700&family=JetBrains+Mono:wght@400;500&display=swap');
        
        :root {{
            --bg-dark: #0d1117;
            --bg-card: #161b22;
            --bg-card-hover: #1c2128;
            --border-color: #30363d;
            --text-primary: #e6edf3;
            --text-secondary: #8b949e;
            --text-muted: #6e7681;
            --accent-blue: #58a6ff;
            --accent-green: #3fb950;
            --accent-yellow: #d29922;
            --accent-red: #f85149;
            --accent-purple: #a371f7;
            --accent-orange: #db6d28;
            --gradient-gold: linear-gradient(135deg, #ffd700 0%, #ffb347 100%);
            --gradient-oil: linear-gradient(135deg, #4a4a4a 0%, #2d2d2d 100%);
            --gradient-ai: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            --gradient-chip: linear-gradient(135deg, #11998e 0%, #38ef7d 100%);
        }}
        
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        
        body {{
            font-family: 'Noto Sans SC', -apple-system, BlinkMacSystemFont, sans-serif;
            background: var(--bg-dark);
            color: var(--text-primary);
            min-height: 100vh;
            line-height: 1.6;
        }}
        
        .container {{
            max-width: 1400px;
            margin: 0 auto;
            padding: 20px;
        }}
        
        /* 头部 */
        .header {{
            text-align: center;
            padding: 40px 0;
            border-bottom: 1px solid var(--border-color);
            margin-bottom: 30px;
        }}
        
        .header h1 {{
            font-size: 2.5rem;
            font-weight: 700;
            background: linear-gradient(135deg, var(--accent-blue), var(--accent-purple));
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
            margin-bottom: 10px;
        }}
        
        .header .meta {{
            color: var(--text-secondary);
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.9rem;
        }}
        
        .header .meta span {{
            margin: 0 15px;
        }}
        
        /* 市场概览卡片 */
        .overview-section {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
            gap: 20px;
            margin-bottom: 40px;
        }}
        
        .overview-card {{
            background: var(--bg-card);
            border: 1px solid var(--border-color);
            border-radius: 12px;
            padding: 24px;
            transition: all 0.3s ease;
        }}
        
        .overview-card:hover {{
            background: var(--bg-card-hover);
            transform: translateY(-2px);
            box-shadow: 0 8px 30px rgba(0,0,0,0.3);
        }}
        
        .overview-card h3 {{
            font-size: 0.9rem;
            color: var(--text-secondary);
            margin-bottom: 12px;
            display: flex;
            align-items: center;
            gap: 8px;
        }}
        
        .overview-card .value {{
            font-size: 2rem;
            font-weight: 700;
            font-family: 'JetBrains Mono', monospace;
        }}
        
        .overview-card .interpretation {{
            margin-top: 12px;
            font-size: 0.9rem;
            color: var(--text-secondary);
            padding: 8px 12px;
            background: rgba(255,255,255,0.03);
            border-radius: 6px;
        }}
        
        /* 叙事卡片 */
        .narratives-section {{
            margin-bottom: 40px;
        }}
        
        .section-title {{
            font-size: 1.5rem;
            font-weight: 600;
            margin-bottom: 24px;
            padding-bottom: 12px;
            border-bottom: 2px solid var(--accent-blue);
            display: inline-block;
        }}
        
        .narrative-card {{
            background: var(--bg-card);
            border: 1px solid var(--border-color);
            border-radius: 16px;
            margin-bottom: 24px;
            overflow: hidden;
            transition: all 0.3s ease;
        }}
        
        .narrative-card:hover {{
            border-color: var(--accent-blue);
            box-shadow: 0 0 30px rgba(88, 166, 255, 0.1);
        }}
        
        .narrative-header {{
            padding: 24px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 1px solid var(--border-color);
        }}
        
        .narrative-header.gold {{ background: linear-gradient(135deg, rgba(255,215,0,0.15) 0%, rgba(255,179,71,0.1) 100%); }}
        .narrative-header.oil {{ background: linear-gradient(135deg, rgba(74,74,74,0.3) 0%, rgba(45,45,45,0.2) 100%); }}
        .narrative-header.ai {{ background: linear-gradient(135deg, rgba(102,126,234,0.15) 0%, rgba(118,75,162,0.1) 100%); }}
        .narrative-header.chip {{ background: linear-gradient(135deg, rgba(17,153,142,0.15) 0%, rgba(56,239,125,0.1) 100%); }}
        .narrative-header.robot {{ background: linear-gradient(135deg, rgba(0,150,199,0.15) 0%, rgba(0,200,199,0.1) 100%); }}
        .narrative-header.default {{ background: linear-gradient(135deg, rgba(88,166,255,0.1) 0%, rgba(163,113,247,0.05) 100%); }}
        
        .narrative-name {{
            font-size: 1.8rem;
            font-weight: 700;
            display: flex;
            align-items: center;
            gap: 12px;
        }}
        
        .narrative-name .emoji {{
            font-size: 2rem;
        }}
        
        .narrative-stage {{
            padding: 8px 20px;
            border-radius: 20px;
            font-weight: 600;
            font-size: 0.9rem;
        }}
        
        .stage-startup {{ background: var(--accent-green); color: #000; }}
        .stage-ferment {{ background: var(--accent-yellow); color: #000; }}
        .stage-climax {{ background: var(--accent-red); color: #fff; }}
        .stage-sprout {{ background: var(--accent-purple); color: #fff; }}
        
        .narrative-body {{
            padding: 24px;
        }}
        
        /* 指标网格 */
        .indicators-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 16px;
            margin-bottom: 24px;
        }}
        
        .indicator-item {{
            background: rgba(255,255,255,0.02);
            border: 1px solid var(--border-color);
            border-radius: 10px;
            padding: 16px;
            text-align: center;
        }}
        
        .indicator-item .label {{
            font-size: 0.8rem;
            color: var(--text-secondary);
            margin-bottom: 8px;
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 6px;
        }}
        
        .indicator-item .value {{
            font-size: 1.5rem;
            font-weight: 700;
            font-family: 'JetBrains Mono', monospace;
        }}
        
        .indicator-item .bar {{
            height: 4px;
            background: var(--border-color);
            border-radius: 2px;
            margin-top: 10px;
            overflow: hidden;
        }}
        
        .indicator-item .bar-fill {{
            height: 100%;
            border-radius: 2px;
            transition: width 0.5s ease;
        }}
        
        .bar-green {{ background: var(--accent-green); }}
        .bar-yellow {{ background: var(--accent-yellow); }}
        .bar-red {{ background: var(--accent-red); }}
        .bar-blue {{ background: var(--accent-blue); }}
        .bar-purple {{ background: var(--accent-purple); }}
        
        .value-green {{ color: var(--accent-green); }}
        .value-yellow {{ color: var(--accent-yellow); }}
        .value-red {{ color: var(--accent-red); }}
        .value-blue {{ color: var(--accent-blue); }}
        
        /* 股票列表 */
        .stocks-section {{
            margin-top: 20px;
        }}
        
        .stocks-title {{
            font-size: 1rem;
            color: var(--text-secondary);
            margin-bottom: 12px;
        }}
        
        .stocks-list {{
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
        }}
        
        .stock-tag {{
            background: rgba(88, 166, 255, 0.1);
            border: 1px solid rgba(88, 166, 255, 0.3);
            padding: 6px 12px;
            border-radius: 6px;
            font-size: 0.85rem;
            font-family: 'JetBrains Mono', monospace;
        }}
        
        /* 操作建议 */
        .action-box {{
            margin-top: 20px;
            padding: 16px 20px;
            border-radius: 10px;
            display: flex;
            align-items: center;
            gap: 12px;
        }}
        
        .action-buy {{ background: rgba(63, 185, 80, 0.15); border: 1px solid var(--accent-green); }}
        .action-hold {{ background: rgba(210, 153, 34, 0.15); border: 1px solid var(--accent-yellow); }}
        .action-caution {{ background: rgba(248, 81, 73, 0.15); border: 1px solid var(--accent-red); }}
        .action-watch {{ background: rgba(139, 148, 158, 0.15); border: 1px solid var(--text-secondary); }}
        
        .action-icon {{
            font-size: 1.5rem;
        }}
        
        .action-text {{
            font-weight: 600;
        }}
        
        .action-reason {{
            color: var(--text-secondary);
            font-size: 0.9rem;
        }}
        
        /* 游资动向 */
        .traders-section {{
            margin-bottom: 40px;
        }}
        
        .trader-item {{
            display: flex;
            align-items: center;
            gap: 16px;
            padding: 16px;
            background: var(--bg-card);
            border: 1px solid var(--border-color);
            border-radius: 10px;
            margin-bottom: 10px;
        }}
        
        .trader-avatar {{
            width: 48px;
            height: 48px;
            border-radius: 50%;
            background: linear-gradient(135deg, var(--accent-blue), var(--accent-purple));
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 1.2rem;
            font-weight: 700;
        }}
        
        .trader-info {{
            flex: 1;
        }}
        
        .trader-name {{
            font-weight: 600;
            margin-bottom: 4px;
        }}
        
        .trader-action {{
            font-size: 0.85rem;
            color: var(--text-secondary);
        }}
        
        .trader-direction {{
            padding: 6px 16px;
            border-radius: 20px;
            font-weight: 600;
            font-size: 0.85rem;
        }}
        
        .direction-buy {{ background: var(--accent-green); color: #000; }}
        .direction-sell {{ background: var(--accent-red); color: #fff; }}
        
        /* 指标说明 */
        .indicator-legend {{
            background: var(--bg-card);
            border: 1px solid var(--border-color);
            border-radius: 12px;
            padding: 24px;
            margin-top: 40px;
        }}
        
        .legend-title {{
            font-size: 1.2rem;
            font-weight: 600;
            margin-bottom: 20px;
            color: var(--text-secondary);
        }}
        
        .legend-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
            gap: 20px;
        }}
        
        .legend-item {{
            padding: 16px;
            background: rgba(255,255,255,0.02);
            border-radius: 8px;
        }}
        
        .legend-item h4 {{
            color: var(--accent-blue);
            margin-bottom: 8px;
            font-size: 0.95rem;
        }}
        
        .legend-item p {{
            font-size: 0.85rem;
            color: var(--text-secondary);
            line-height: 1.5;
        }}
        
        /* 数据来源 */
        .data-source {{
            text-align: center;
            padding: 30px;
            color: var(--text-muted);
            font-size: 0.85rem;
            border-top: 1px solid var(--border-color);
            margin-top: 40px;
        }}
        
        /* 动画 */
        @keyframes fadeInUp {{
            from {{
                opacity: 0;
                transform: translateY(20px);
            }}
            to {{
                opacity: 1;
                transform: translateY(0);
            }}
        }}
        
        .animate-in {{
            animation: fadeInUp 0.5s ease forwards;
        }}
        
        .narrative-card:nth-child(1) {{ animation-delay: 0.1s; }}
        .narrative-card:nth-child(2) {{ animation-delay: 0.2s; }}
        .narrative-card:nth-child(3) {{ animation-delay: 0.3s; }}
        .narrative-card:nth-child(4) {{ animation-delay: 0.4s; }}
    </style>
</head>
<body>
    <div class="container">
        <header class="header">
            <h1>🎯 Narrative Hunter</h1>
            <p class="meta">
                <span>📅 {date_display}</span>
                <span>⏰ {time_display}</span>
                <span>💡 叙事驱动交易分析系统</span>
            </p>
        </header>
        
        <!-- 市场概览 -->
        <section class="overview-section">
            <div class="overview-card">
                <h3>📈 涨停家数</h3>
                <div class="value value-green">{market_overview.get('limit_up_count', 0)}</div>
                <div class="interpretation">{market_overview.get('interpretation', '数据获取中...')}</div>
            </div>
            
            <div class="overview-card">
                <h3>🏢 拉萨系占比</h3>
                <div class="value value-{'red' if lhasa_analysis.get('lhasa_ratio', 0) > 15 else 'yellow' if lhasa_analysis.get('lhasa_ratio', 0) > 5 else 'green'}">{lhasa_analysis.get('lhasa_ratio', 0):.1f}%</div>
                <div class="interpretation">{lhasa_analysis.get('interpretation', '分析散户资金活跃度')}</div>
            </div>
            
            <div class="overview-card">
                <h3>🎭 活跃叙事数</h3>
                <div class="value value-blue">{len(narratives)}</div>
                <div class="interpretation">今日识别到的主要市场叙事</div>
            </div>
            
            <div class="overview-card">
                <h3>🎯 游资动向</h3>
                <div class="value value-purple">{len(famous_traders)}</div>
                <div class="interpretation">知名游资席位活动记录</div>
            </div>
        </section>
'''
    
    # 知名游资动向
    if famous_traders:
        # 获取数据日期
        data_date = famous_traders[0].get('data_date', '未知')
        html += f'''
        <section class="traders-section">
            <h2 class="section-title">🎯 知名游资动向 <span style="font-size: 0.8rem; color: var(--text-secondary); font-weight: normal; margin-left: 10px;">(数据日期: {data_date})</span></h2>
'''
        for trader in famous_traders[:6]:
            direction_class = 'direction-buy' if trader.get('direction') == '买入' else 'direction-sell'
            avatar_letter = trader.get('trader', '?')[0]
            
            # 今日表现标签
            today_perf = trader.get('today_performance', '')
            perf_html = f'<span class="stock-tag" style="background: rgba(248, 81, 73, 0.2); color: #ff7b72; border-color: #ff7b72;">{today_perf}</span>' if '涨停' in today_perf else ''
            
            html += f'''
            <div class="trader-item">
                <div class="trader-avatar">{avatar_letter}</div>
                <div class="trader-info">
                    <div class="trader-name">{trader.get('trader', '未知')}</div>
                    <div class="trader-action">
                        {trader.get('stock_name', '')} · {trader.get('amount', 0)/10000:.0f}万
                        {perf_html}
                    </div>
                </div>
                <span class="trader-direction {direction_class}">{trader.get('direction', '未知')}</span>
            </div>
'''
        html += '</section>'
    
    # 叙事详情
    html += '''
        <section class="narratives-section">
            <h2 class="section-title">🎭 叙事详细分析</h2>
'''
    
    # 叙事名称到样式的映射
    narrative_styles = {
        '黄金': ('gold', '🥇', '#ffd700'),
        '石油能源': ('oil', '🛢️', '#4a4a4a'),
        '人工智能': ('ai', '🤖', '#667eea'),
        '半导体': ('chip', '💾', '#11998e'),
        '机器人': ('robot', '🦾', '#0096c7'),
        '新能源': ('default', '⚡', '#38ef7d'),
        '医药': ('default', '💊', '#ff6b6b'),
        '消费': ('default', '🛒', '#ffd93d'),
        '军工': ('default', '✈️', '#6c757d'),
        '数字经济': ('default', '📊', '#6c5ce7'),
        '低空经济': ('default', '🚁', '#00cec9'),
        '算力': ('default', '🖥️', '#fdcb6e'),
    }
    
    for narrative_name, narrative_data in narratives.items():
        stocks = narrative_data.get('stocks', [])
        indicators = narrative_data.get('indicators', {})
        
        style_class, emoji, color = narrative_styles.get(narrative_name, ('default', '📌', '#58a6ff'))
        
        # 阶段样式
        stage = indicators.get('stage', '观察中')
        stage_class = {
            '萌芽期': 'stage-sprout',
            '启动期': 'stage-startup',
            '发酵期': 'stage-ferment',
            '高潮期': 'stage-climax',
        }.get(stage, 'stage-sprout')
        
        # 操作建议样式
        action = indicators.get('action', '观察中')
        action_class = 'action-buy' if '建仓' in action else \
                      'action-hold' if '持有' in action else \
                      'action-caution' if '减仓' in action or '谨慎' in action else 'action-watch'
        action_icon = '✅' if '建仓' in action else '📊' if '持有' in action else '⚠️' if '减仓' in action or '谨慎' in action else '👀'
        
        # 指标颜色
        nis = indicators.get('nis_score', 0)
        edi = indicators.get('edi_score', 0)
        ndw = indicators.get('ndw_score', 0)
        r0 = indicators.get('r0_value', 0)
        
        nis_color = 'green' if nis > 60 else 'yellow' if nis > 30 else 'blue'
        edi_color = 'green' if edi > 60 else 'yellow' if edi > 30 else 'blue'
        ndw_color = 'red' if ndw > 60 else 'yellow' if ndw > 40 else 'green'
        r0_color = 'red' if r0 > 2.5 else 'yellow' if r0 > 1 else 'green'
        
        html += f'''
            <div class="narrative-card animate-in">
                <div class="narrative-header {style_class}">
                    <div class="narrative-name">
                        <span class="emoji">{emoji}</span>
                        {narrative_name}
                    </div>
                    <span class="narrative-stage {stage_class}">{stage}</span>
                </div>
                <div class="narrative-body">
                    <div class="indicators-grid">
                        <div class="indicator-item">
                            <div class="label">📊 NIS 叙事强度</div>
                            <div class="value value-{nis_color}">{nis:.1f}</div>
                            <div class="bar"><div class="bar-fill bar-{nis_color}" style="width: {min(100, nis)}%"></div></div>
                        </div>
                        <div class="indicator-item">
                            <div class="label">🌊 EDI 情绪扩散</div>
                            <div class="value value-{edi_color}">{edi:.1f}</div>
                            <div class="bar"><div class="bar-fill bar-{edi_color}" style="width: {min(100, edi)}%"></div></div>
                        </div>
                        <div class="indicator-item">
                            <div class="label">⚠️ NDW 瓦解预警</div>
                            <div class="value value-{ndw_color}">{ndw:.0f}</div>
                            <div class="bar"><div class="bar-fill bar-{ndw_color}" style="width: {min(100, ndw)}%"></div></div>
                        </div>
                        <div class="indicator-item">
                            <div class="label">📈 R0 传播系数</div>
                            <div class="value value-{r0_color}">{r0:.2f}</div>
                            <div class="bar"><div class="bar-fill bar-{r0_color}" style="width: {min(100, r0*30)}%"></div></div>
                        </div>
                        <div class="indicator-item">
                            <div class="label">🔥 热度评分</div>
                            <div class="value value-blue">{indicators.get('heat_score', 0):.0f}</div>
                            <div class="bar"><div class="bar-fill bar-blue" style="width: {min(100, indicators.get('heat_score', 0))}%"></div></div>
                        </div>
                        <div class="indicator-item">
                            <div class="label">📊 连板高度</div>
                            <div class="value value-purple">{indicators.get('details', {}).get('max_continuous', 0)}板</div>
                            <div class="bar"><div class="bar-fill bar-purple" style="width: {min(100, indicators.get('details', {}).get('max_continuous', 0)*15)}%"></div></div>
                        </div>
                    </div>
                    
                    <div class="stocks-section">
                        <div class="stocks-title">📌 相关股票 ({len(stocks)}只)</div>
                        <div class="stocks-list">
'''
        for stock in stocks[:8]:
            html += f'''<span class="stock-tag">{stock.get('name', '')} {stock.get('code', '')}</span>'''
        
        if len(stocks) > 8:
            html += f'''<span class="stock-tag">+{len(stocks)-8}只</span>'''
        
        # 生成操作建议理由
        reason = ""
        if '建仓' in action:
            reason = f"NIS={nis:.0f}强势，R0={r0:.2f}>1传播扩张，NDW={ndw:.0f}低位安全"
        elif '持有' in action:
            reason = f"叙事处于{stage}，传播稳定，关注NDW变化"
        elif '谨慎' in action or '减仓' in action:
            reason = f"NDW={ndw:.0f}预警升高，{stage}后期需控制风险"
        else:
            reason = f"叙事尚在萌芽，R0={r0:.2f}<1未形成有效传播"
        
        html += f'''
                        </div>
                    </div>
                    
                    <div class="action-box {action_class}">
                        <span class="action-icon">{action_icon}</span>
                        <div>
                            <div class="action-text">{action}</div>
                            <div class="action-reason">{reason}</div>
                        </div>
                    </div>
                </div>
            </div>
'''
    
    # 如果没有识别到叙事
    if not narratives:
        html += '''
            <div class="narrative-card">
                <div class="narrative-header default">
                    <div class="narrative-name">
                        <span class="emoji">🔍</span>
                        暂未识别到明显叙事
                    </div>
                </div>
                <div class="narrative-body">
                    <p style="color: var(--text-secondary); text-align: center; padding: 40px;">
                        今日涨停股中未匹配到预设的叙事关键词<br>
                        可能是市场分散或新叙事需要手动添加
                    </p>
                </div>
            </div>
'''
    
    html += '''
        </section>
        
        <!-- 指标说明 -->
        <div class="indicator-legend">
            <h3 class="legend-title">📚 指标说明</h3>
            <div class="legend-grid">
                <div class="legend-item">
                    <h4>NIS - 叙事强度指数</h4>
                    <p>综合衡量叙事的市场影响力。基于涨停股数量(30%)、连板高度(40%)、人气排名(30%)计算。>60为强势叙事。</p>
                </div>
                <div class="legend-item">
                    <h4>EDI - 情绪扩散指数</h4>
                    <p>衡量叙事在市场中的传播广度。涨停股越多，扩散越广。>60说明叙事已被广泛认知。</p>
                </div>
                <div class="legend-item">
                    <h4>NDW - 叙事瓦解预警</h4>
                    <p>预警叙事可能的衰退信号。考虑阶段位置和连板高度。>60需警惕叙事见顶风险。</p>
                </div>
                <div class="legend-item">
                    <h4>R0 - 传播系数</h4>
                    <p>源自传染病模型的指标。R0>1表示叙事在扩张，<1表示收缩。类似SIRS-V模型中的β/γ。</p>
                </div>
                <div class="legend-item">
                    <h4>拉萨系占比</h4>
                    <p>东方财富拉萨营业部的成交占比，反映散户游资活跃度。>15%说明散户情绪过热。</p>
                </div>
                <div class="legend-item">
                    <h4>连板高度</h4>
                    <p>该叙事中最高连板股票的连板天数。>5板说明有龙头效应，但也意味着高位风险。</p>
                </div>
            </div>
        </div>
        
        <footer class="data-source">
            <p>数据来源: AkShare · 东方财富 · 同花顺 · 雪球</p>
            <p>Narrative Hunter v2.0 · 叙事经济学驱动的A股交易系统</p>
        </footer>
    </div>
</body>
</html>
'''
    
    # 写入文件
    if output_path is None:
        output_path = f"output/narrative_report_{trade_date}.html"
    
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html)
    
    return output_path


def main():
    """主函数 - 读取分析结果并生成报告"""
    import glob
    
    # 查找最新的分析结果
    json_files = glob.glob("output/analysis_*.json")
    if not json_files:
        print("❌ 未找到分析结果文件，请先运行 realtime_analyzer.py")
        return
    
    latest_file = max(json_files, key=os.path.getmtime)
    print(f"📂 读取分析结果: {latest_file}")
    
    with open(latest_file, 'r', encoding='utf-8') as f:
        results = json.load(f)
    
    # 生成报告
    output_path = generate_narrative_report(results)
    print(f"✅ 报告已生成: {output_path}")
    
    # 打开报告
    abs_path = os.path.abspath(output_path)
    webbrowser.open(f'file://{abs_path}')
    print("🌐 已在浏览器中打开报告")


if __name__ == "__main__":
    main()
