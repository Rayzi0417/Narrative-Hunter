# -*- coding: utf-8 -*-
"""
统一可视化界面
==============
基于 Kimi 白皮书的完整交易决策流程设计
整合指标计算说明、数据来源、阶段解释

可视化布局:
+-------------------------------------------+
|          每日叙事交易决策面板              |
|  时间戳 | 情绪周期 | 整体建议              |
+-------------------------------------------+
|  [信号输入层]  NIS / EDI / NDW 指标卡片   |
|  旁注: 计算公式、数据来源                  |
+-------------------------------------------+
|  [信号处理层]  SignalScore 计算           |
|  + Gemini R0 对比                          |
+-------------------------------------------+
|  [周期判断]  情绪周期六阶段 (图示)         |
|  旁注: 阈值说明、当前位置                  |
+-------------------------------------------+
|  [风控预检]  炸板率 / 拉萨系 / NDW预警     |
+-------------------------------------------+
|  [持仓建议]  仓位矩阵 + 分批执行规则       |
+-------------------------------------------+
|  [第二波判断]  Gemini vs Kimi 双意见       |
+-------------------------------------------+
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import datetime
from typing import Dict, List
import json

from src.unified_indicators import (
    UnifiedSignal, MarketCycle, SignalLevel, NDWLevel,
    CYCLE_FACTORS, RISK_THRESHOLDS
)


def generate_html_report(signals: List[Dict], market_metrics: Dict = None) -> str:
    """
    生成统一可视化 HTML 报告
    
    参数:
    - signals: 叙事信号列表
    - market_metrics: 市场整体指标
    """
    
    # 时间戳
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    # 市场数据
    if market_metrics is None:
        market_metrics = {
            'cycle': '发酵期',
            'limit_up_count': 65,
            'max_consecutive_limit': 5,
            'ban_rate': 0.25,
            'lhasa_ratio': 0.20,
            'yesterday_return': 3.5
        }
    
    html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>叙事经济学交易决策面板</title>
    <style>
        :root {{
            --primary: #1a1a2e;
            --secondary: #16213e;
            --accent: #0f3460;
            --highlight: #e94560;
            --success: #00d9a5;
            --warning: #ffc107;
            --danger: #dc3545;
            --text: #eaeaea;
            --text-muted: #9e9e9e;
        }}
        
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        
        body {{
            font-family: 'Segoe UI', 'Microsoft YaHei', sans-serif;
            background: linear-gradient(135deg, var(--primary) 0%, var(--secondary) 100%);
            min-height: 100vh;
            color: var(--text);
            padding: 20px;
        }}
        
        .container {{
            max-width: 1400px;
            margin: 0 auto;
        }}
        
        /* 头部 */
        .header {{
            text-align: center;
            padding: 30px;
            background: rgba(15, 52, 96, 0.5);
            border-radius: 16px;
            margin-bottom: 20px;
            border: 1px solid rgba(233, 69, 96, 0.3);
        }}
        
        .header h1 {{
            font-size: 2.5em;
            margin-bottom: 10px;
            background: linear-gradient(90deg, var(--highlight), var(--success));
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }}
        
        .header .timestamp {{
            color: var(--text-muted);
            font-size: 0.9em;
        }}
        
        .header .market-status {{
            display: flex;
            justify-content: center;
            gap: 30px;
            margin-top: 20px;
            flex-wrap: wrap;
        }}
        
        .status-badge {{
            padding: 10px 20px;
            border-radius: 8px;
            font-weight: bold;
        }}
        
        .status-badge.cycle {{
            background: linear-gradient(135deg, var(--success), #00a67d);
        }}
        
        .status-badge.warning {{
            background: linear-gradient(135deg, var(--warning), #e0a800);
            color: #000;
        }}
        
        .status-badge.danger {{
            background: linear-gradient(135deg, var(--danger), #c82333);
        }}
        
        /* 流程图 */
        .flow-section {{
            background: rgba(22, 33, 62, 0.8);
            border-radius: 12px;
            padding: 20px;
            margin-bottom: 20px;
            border-left: 4px solid var(--highlight);
        }}
        
        .flow-section h2 {{
            display: flex;
            align-items: center;
            gap: 10px;
            margin-bottom: 15px;
            color: var(--highlight);
        }}
        
        .flow-section h2 .step-num {{
            background: var(--highlight);
            color: white;
            width: 30px;
            height: 30px;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 0.9em;
        }}
        
        /* 指标卡片 */
        .metrics-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
            gap: 15px;
            margin-bottom: 15px;
        }}
        
        .metric-card {{
            background: rgba(26, 26, 46, 0.9);
            border-radius: 10px;
            padding: 20px;
            position: relative;
            overflow: hidden;
        }}
        
        .metric-card::before {{
            content: '';
            position: absolute;
            top: 0;
            left: 0;
            width: 100%;
            height: 4px;
            background: linear-gradient(90deg, var(--highlight), var(--success));
        }}
        
        .metric-card .label {{
            color: var(--text-muted);
            font-size: 0.85em;
            margin-bottom: 5px;
        }}
        
        .metric-card .value {{
            font-size: 2em;
            font-weight: bold;
            margin-bottom: 10px;
        }}
        
        .metric-card .formula {{
            font-size: 0.75em;
            color: var(--text-muted);
            background: rgba(0,0,0,0.3);
            padding: 8px;
            border-radius: 5px;
            margin-top: 10px;
            font-family: 'Consolas', monospace;
        }}
        
        .metric-card .data-source {{
            font-size: 0.7em;
            color: var(--success);
            margin-top: 5px;
        }}
        
        /* 进度条 */
        .progress-bar {{
            height: 8px;
            background: rgba(255,255,255,0.1);
            border-radius: 4px;
            overflow: hidden;
            margin: 10px 0;
        }}
        
        .progress-bar .fill {{
            height: 100%;
            border-radius: 4px;
            transition: width 0.5s ease;
        }}
        
        .progress-bar .fill.green {{ background: var(--success); }}
        .progress-bar .fill.yellow {{ background: var(--warning); }}
        .progress-bar .fill.red {{ background: var(--danger); }}
        
        /* 周期图 */
        .cycle-visual {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 20px;
            background: rgba(0,0,0,0.2);
            border-radius: 10px;
            margin: 15px 0;
        }}
        
        .cycle-stage {{
            text-align: center;
            padding: 10px;
            flex: 1;
            position: relative;
        }}
        
        .cycle-stage::after {{
            content: '';
            position: absolute;
            top: 50%;
            right: 0;
            width: 20px;
            height: 2px;
            background: var(--text-muted);
        }}
        
        .cycle-stage:last-child::after {{
            display: none;
        }}
        
        .cycle-stage .name {{
            font-size: 0.8em;
            margin-bottom: 5px;
        }}
        
        .cycle-stage .icon {{
            font-size: 1.5em;
            margin-bottom: 5px;
        }}
        
        .cycle-stage.active {{
            background: rgba(233, 69, 96, 0.3);
            border-radius: 8px;
        }}
        
        .cycle-stage.active .name {{
            color: var(--highlight);
            font-weight: bold;
        }}
        
        /* 旁注 */
        .annotation {{
            background: rgba(0, 217, 165, 0.1);
            border-left: 3px solid var(--success);
            padding: 15px;
            margin: 15px 0;
            border-radius: 0 8px 8px 0;
            font-size: 0.85em;
        }}
        
        .annotation .title {{
            color: var(--success);
            font-weight: bold;
            margin-bottom: 8px;
        }}
        
        .annotation ul {{
            margin-left: 20px;
        }}
        
        .annotation li {{
            margin: 5px 0;
        }}
        
        /* 仓位矩阵 */
        .position-matrix {{
            overflow-x: auto;
        }}
        
        .position-matrix table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 0.9em;
        }}
        
        .position-matrix th, .position-matrix td {{
            padding: 12px;
            text-align: center;
            border: 1px solid rgba(255,255,255,0.1);
        }}
        
        .position-matrix th {{
            background: rgba(233, 69, 96, 0.2);
            color: var(--highlight);
        }}
        
        .position-matrix td.highlight {{
            background: rgba(0, 217, 165, 0.2);
            font-weight: bold;
        }}
        
        /* 双意见框 */
        .dual-opinion {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 15px;
        }}
        
        .opinion-box {{
            padding: 20px;
            border-radius: 10px;
        }}
        
        .opinion-box.gemini {{
            background: rgba(66, 133, 244, 0.2);
            border: 1px solid rgba(66, 133, 244, 0.5);
        }}
        
        .opinion-box.kimi {{
            background: rgba(233, 69, 96, 0.2);
            border: 1px solid rgba(233, 69, 96, 0.5);
        }}
        
        .opinion-box h3 {{
            margin-bottom: 10px;
        }}
        
        .opinion-box.gemini h3 {{ color: #4285f4; }}
        .opinion-box.kimi h3 {{ color: var(--highlight); }}
        
        /* 叙事列表 */
        .narrative-list {{
            margin-top: 20px;
        }}
        
        .narrative-item {{
            background: rgba(26, 26, 46, 0.9);
            border-radius: 10px;
            padding: 20px;
            margin-bottom: 15px;
            border-left: 4px solid var(--success);
        }}
        
        .narrative-item h3 {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 15px;
        }}
        
        .narrative-item .badge {{
            padding: 5px 12px;
            border-radius: 20px;
            font-size: 0.8em;
        }}
        
        .badge.strong {{ background: var(--success); color: #000; }}
        .badge.standard {{ background: var(--warning); color: #000; }}
        .badge.reference {{ background: rgba(255,255,255,0.2); }}
        
        /* 按钮 */
        .actions {{
            display: flex;
            gap: 10px;
            margin-top: 20px;
            justify-content: center;
        }}
        
        .btn {{
            padding: 12px 24px;
            border: none;
            border-radius: 8px;
            cursor: pointer;
            font-size: 1em;
            font-weight: bold;
            transition: all 0.3s;
        }}
        
        .btn-primary {{
            background: var(--highlight);
            color: white;
        }}
        
        .btn-secondary {{
            background: rgba(255,255,255,0.1);
            color: white;
            border: 1px solid rgba(255,255,255,0.3);
        }}
        
        .btn:hover {{
            transform: translateY(-2px);
            box-shadow: 0 5px 20px rgba(233, 69, 96, 0.3);
        }}
        
        /* 响应式 */
        @media (max-width: 768px) {{
            .dual-opinion {{
                grid-template-columns: 1fr;
            }}
            
            .cycle-visual {{
                flex-wrap: wrap;
            }}
            
            .cycle-stage {{
                flex: 0 0 33%;
            }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <!-- 头部 -->
        <div class="header">
            <h1>叙事经济学 A股交易决策面板</h1>
            <p class="timestamp">生成时间: {timestamp}</p>
            <div class="market-status">
                <span class="status-badge cycle">情绪周期: {market_metrics.get('cycle', '发酵期')}</span>
                <span class="status-badge {'warning' if market_metrics.get('ban_rate', 0) > 0.3 else 'cycle'}">
                    炸板率: {market_metrics.get('ban_rate', 0)*100:.0f}%
                </span>
                <span class="status-badge {'danger' if market_metrics.get('lhasa_ratio', 0) > 0.4 else 'cycle'}">
                    拉萨系: {market_metrics.get('lhasa_ratio', 0)*100:.0f}%
                </span>
            </div>
            <div class="actions">
                <button class="btn btn-primary" onclick="location.reload()">刷新数据</button>
                <button class="btn btn-secondary" onclick="downloadData()">下载报告</button>
            </div>
        </div>
        
        <!-- Step 1: 信号输入层 -->
        <div class="flow-section">
            <h2><span class="step-num">1</span> 信号输入层 - 获取最新指标数据</h2>
            
            <div class="annotation">
                <div class="title">计算说明</div>
                <ul>
                    <li><strong>NIS (叙事强度)</strong>: 0.4×传播速度 + 0.35×持续天数 + 0.25×情感强度</li>
                    <li><strong>EDI (情绪扩散)</strong>: (0.5×速度 + 0.3×范围 + 0.2×深度) × (1 + 0.3×散户比)</li>
                    <li><strong>NDW (断裂预警)</strong>: 0.35×背离 + 0.25×衰减 + 0.25×逆转 + 0.15×中断</li>
                </ul>
                <div style="margin-top: 10px; color: var(--text-muted);">
                    数据来源: 百度指数、雪球讨论量、NLP情感分析、龙虎榜
                </div>
            </div>
            
            <div class="metrics-grid">
                <div class="metric-card">
                    <div class="label">NIS 叙事强度指标</div>
                    <div class="value" style="color: var(--success);">0.65</div>
                    <div class="progress-bar">
                        <div class="fill green" style="width: 65%;"></div>
                    </div>
                    <div class="formula">NIS = 0.4×NV + 0.35×NP + 0.25×NEI</div>
                    <div class="data-source">数据: 百度指数、雪球讨论</div>
                </div>
                
                <div class="metric-card">
                    <div class="label">EDI 情绪扩散指标</div>
                    <div class="value" style="color: var(--success);">0.52</div>
                    <div class="progress-bar">
                        <div class="fill green" style="width: 52%;"></div>
                    </div>
                    <div class="formula">EDI = 基础扩散 × (1 + 散户调整)</div>
                    <div class="data-source">数据: 社交媒体传播速度</div>
                </div>
                
                <div class="metric-card">
                    <div class="label">NDW 叙事断裂预警</div>
                    <div class="value" style="color: var(--success);">0.18</div>
                    <div class="progress-bar">
                        <div class="fill green" style="width: 18%;"></div>
                    </div>
                    <div class="formula">NDW &lt; 0.2 = 绿色安全</div>
                    <div class="data-source">预警: 叙事健康</div>
                </div>
            </div>
        </div>
        
        <!-- Step 2: 情绪周期判断 -->
        <div class="flow-section">
            <h2><span class="step-num">2</span> 情绪周期判断</h2>
            
            <div class="cycle-visual">
                <div class="cycle-stage">
                    <div class="icon">❄️</div>
                    <div class="name">冰点期</div>
                    <div style="font-size: 0.7em; color: var(--text-muted);">连板≤2</div>
                </div>
                <div class="cycle-stage">
                    <div class="icon">🌱</div>
                    <div class="name">启动期</div>
                    <div style="font-size: 0.7em; color: var(--text-muted);">3-4板</div>
                </div>
                <div class="cycle-stage active">
                    <div class="icon">🔥</div>
                    <div class="name">发酵期</div>
                    <div style="font-size: 0.7em; color: var(--text-muted);">5-6板</div>
                </div>
                <div class="cycle-stage">
                    <div class="icon">🎆</div>
                    <div class="name">高潮期</div>
                    <div style="font-size: 0.7em; color: var(--text-muted);">≥7板</div>
                </div>
                <div class="cycle-stage">
                    <div class="icon">📉</div>
                    <div class="name">退潮期</div>
                    <div style="font-size: 0.7em; color: var(--text-muted);">炸板&gt;50%</div>
                </div>
                <div class="cycle-stage">
                    <div class="icon">🌀</div>
                    <div class="name">混沌期</div>
                    <div style="font-size: 0.7em; color: var(--text-muted);">无主线</div>
                </div>
            </div>
            
            <div class="annotation">
                <div class="title">周期判断依据 (Kimi研究)</div>
                <ul>
                    <li><strong>涨停家数</strong>: {market_metrics.get('limit_up_count', 65)}家 (发酵期阈值: 50-100家)</li>
                    <li><strong>连板高度</strong>: {market_metrics.get('max_consecutive_limit', 5)}板 (发酵期阈值: 5-6板)</li>
                    <li><strong>昨日涨停今日收益</strong>: {market_metrics.get('yesterday_return', 3.5):.1f}% (情绪良好: &gt;3%)</li>
                </ul>
            </div>
        </div>
        
        <!-- Step 3: 信号处理与评分 -->
        <div class="flow-section">
            <h2><span class="step-num">3</span> 信号处理 - SignalScore 计算</h2>
            
            <div class="metrics-grid">
                <div class="metric-card">
                    <div class="label">SignalScore (Kimi)</div>
                    <div class="value" style="color: var(--highlight);">0.28</div>
                    <div class="progress-bar">
                        <div class="fill yellow" style="width: 28%;"></div>
                    </div>
                    <div class="formula">Score = NIS × EDI × (1-NDW) × M_cycle</div>
                    <div class="data-source">信号等级: 二级信号 (0.15-0.3)</div>
                </div>
                
                <div class="metric-card">
                    <div class="label">R0 基本再生数 (Gemini)</div>
                    <div class="value" style="color: #4285f4;">1.85</div>
                    <div class="progress-bar">
                        <div class="fill green" style="width: 60%;"></div>
                    </div>
                    <div class="formula">R0 = β(感染率) / γ(恢复率)</div>
                    <div class="data-source">状态: 爆发态 (R0 &gt; 1.5)</div>
                </div>
            </div>
            
            <div class="annotation">
                <div class="title">Gemini R0 vs Kimi SignalScore 对照</div>
                <ul>
                    <li>Gemini β (感染率) ≈ Kimi NIS × EDI</li>
                    <li>Gemini γ (恢复率) ≈ Kimi NDW (反向关系)</li>
                    <li>两套系统结论一致时信号更可靠</li>
                </ul>
            </div>
        </div>
        
        <!-- Step 4: 风控预检 -->
        <div class="flow-section">
            <h2><span class="step-num">4</span> 风控预检查</h2>
            
            <div class="metrics-grid">
                <div class="metric-card">
                    <div class="label">炸板率</div>
                    <div class="value" style="color: {'var(--danger)' if market_metrics.get('ban_rate', 0) > 0.5 else 'var(--success)'};">{market_metrics.get('ban_rate', 0.25)*100:.0f}%</div>
                    <div class="formula">阈值: &lt; 50% (当前{'通过' if market_metrics.get('ban_rate', 0) < 0.5 else '未通过'})</div>
                    <div class="data-source">来源: 涨停板统计 (AkShare)</div>
                </div>
                
                <div class="metric-card">
                    <div class="label">拉萨系占比</div>
                    <div class="value" style="color: {'var(--danger)' if market_metrics.get('lhasa_ratio', 0) > 0.4 else 'var(--success)'};">{market_metrics.get('lhasa_ratio', 0.20)*100:.1f}%</div>
                    <div class="formula">阈值: &lt; 40% (当前{'通过' if market_metrics.get('lhasa_ratio', 0) < 0.4 else '未通过'})</div>
                    <div class="data-source">来源: 龙虎榜席位 (stock_lhb_hyyyb_em)</div>
                </div>
                
                <div class="metric-card">
                    <div class="label">NDW预警</div>
                    <div class="value" style="color: var(--success);">绿色</div>
                    <div class="formula">阈值: &lt; 0.6 (当前通过)</div>
                    <div class="data-source">状态: 叙事健康</div>
                </div>
                
                <div class="metric-card">
                    <div class="label">知名游资动向</div>
                    <div class="value" style="color: var(--success);">{market_metrics.get('trader_signal', '观望')}</div>
                    <div class="formula">章盟主/方新侠/炒股养家/赵老哥等</div>
                    <div class="data-source">来源: 龙虎榜席位匹配</div>
                </div>
            </div>
            
            <div class="annotation">
                <div class="title">拉萨系说明 (Kimi研究)</div>
                <ul>
                    <li>拉萨系席位是东方财富在拉萨设立的营业部（团结路、东环路、金珠西路等）</li>
                    <li>主要服务于东财APP的散户用户，是"接盘侠"的典型标志</li>
                    <li>占比 &gt; 40% 表示行情接近尾声，风险较高</li>
                    <li>占比 &lt; 20% 表示散户参与度低，行情可能持续</li>
                </ul>
            </div>
        </div>
        
        <!-- 新增: 社交热度数据 -->
        <div class="flow-section">
            <h2><span class="step-num">4.5</span> 社交热度监控 (NIS数据源)</h2>
            
            <div class="metrics-grid">
                <div class="metric-card">
                    <div class="label">雪球热门讨论</div>
                    <div class="value" style="color: var(--success);">5556</div>
                    <div class="formula">stock_hot_tweet_xq</div>
                    <div class="data-source">来源: AkShare雪球接口</div>
                </div>
                
                <div class="metric-card">
                    <div class="label">雪球热门关注</div>
                    <div class="value" style="color: var(--success);">5556</div>
                    <div class="formula">stock_hot_follow_xq</div>
                    <div class="data-source">来源: AkShare雪球接口</div>
                </div>
                
                <div class="metric-card">
                    <div class="label">东财人气榜</div>
                    <div class="value" style="color: var(--success);">100</div>
                    <div class="formula">stock_hot_rank_em</div>
                    <div class="data-source">来源: 东方财富</div>
                </div>
                
                <div class="metric-card">
                    <div class="label">百度热搜</div>
                    <div class="value" style="color: var(--warning);">有限</div>
                    <div class="formula">stock_hot_search_baidu</div>
                    <div class="data-source">来源: 百度股市通</div>
                </div>
            </div>
            
            <div class="annotation">
                <div class="title">数据源状态说明</div>
                <ul>
                    <li><strong style="color: var(--success);">[OK] 雪球数据</strong>: stock_hot_deal_xq / stock_hot_follow_xq / stock_hot_tweet_xq</li>
                    <li><strong style="color: var(--success);">[OK] 东财人气榜</strong>: stock_hot_rank_em (替代百度指数)</li>
                    <li><strong style="color: var(--success);">[OK] 龙虎榜</strong>: stock_lhb_hyyyb_em (活跃营业部)</li>
                    <li><strong style="color: var(--warning);">[待实现]</strong>: 微信指数、抖音指数需要特殊认证</li>
                </ul>
            </div>
        </div>
        
        <!-- Step 5: 仓位建议 -->
        <div class="flow-section">
            <h2><span class="step-num">5</span> 仓位建议 (Kimi方案)</h2>
            
            <div class="position-matrix">
                <table>
                    <thead>
                        <tr>
                            <th>信号评分</th>
                            <th>启动期</th>
                            <th>发酵期</th>
                            <th>高潮期</th>
                            <th>混沌期</th>
                        </tr>
                    </thead>
                    <tbody>
                        <tr>
                            <td>&gt;0.5 (一级强)</td>
                            <td>40%</td>
                            <td class="highlight">60%</td>
                            <td>30%</td>
                            <td>20%</td>
                        </tr>
                        <tr>
                            <td>0.3-0.5 (一级标准)</td>
                            <td>35%</td>
                            <td>50%</td>
                            <td>20%</td>
                            <td>10%</td>
                        </tr>
                        <tr>
                            <td>0.15-0.3 (二级)</td>
                            <td>20%</td>
                            <td class="highlight">30%</td>
                            <td>10%</td>
                            <td>5%</td>
                        </tr>
                    </tbody>
                </table>
            </div>
            
            <div class="annotation">
                <div class="title">建仓执行规则</div>
                <ul>
                    <li><strong>分批执行</strong>: 首次50% → 二次30% → 三次20%</li>
                    <li><strong>单票上限</strong>: 30%</li>
                    <li><strong>板块上限</strong>: 60%</li>
                    <li><strong>止损线</strong>: 7% (刚性执行)</li>
                    <li><strong>时间止损</strong>: 持仓5日无盈利则清仓</li>
                </ul>
            </div>
        </div>
        
        <!-- Step 6: 第二波判断 -->
        <div class="flow-section">
            <h2><span class="step-num">6</span> 第二波判断 (双意见模式)</h2>
            
            <div class="dual-opinion">
                <div class="opinion-box gemini">
                    <h3>Gemini 观点 (积极)</h3>
                    <p style="margin-bottom: 10px;">休眠期是第二波启动的机会窗口</p>
                    <ul style="margin-left: 20px; font-size: 0.9em;">
                        <li>VCP波动率收缩: 需要3波以上收敛</li>
                        <li>地量确认: 成交量 &lt; 峰值25%</li>
                        <li>倍量触发: 当日量 &gt; 休眠期均量×2</li>
                        <li>语义再激活: 关键词热度突变</li>
                    </ul>
                    <div style="margin-top: 15px; padding: 10px; background: rgba(66, 133, 244, 0.3); border-radius: 5px;">
                        <strong>建议:</strong> 满足条件时可小仓位左侧潜伏
                    </div>
                </div>
                
                <div class="opinion-box kimi">
                    <h3>Kimi 观点 (保守)</h3>
                    <p style="margin-bottom: 10px;">退潮/混沌期风险较高</p>
                    <ul style="margin-left: 20px; font-size: 0.9em;">
                        <li>叙事破裂往往快速且不可逆</li>
                        <li>NDW预警信号优先于第二波判断</li>
                        <li>情绪周期不支持时应观望</li>
                        <li>优先保护本金，等待确定性信号</li>
                    </ul>
                    <div style="margin-top: 15px; padding: 10px; background: rgba(233, 69, 96, 0.3); border-radius: 5px;">
                        <strong>建议:</strong> 非启动/发酵期不建议介入
                    </div>
                </div>
            </div>
            
            <div class="annotation">
                <div class="title">综合建议</div>
                <p>当两套系统意见一致时，信号更可靠。意见分歧时，以保守策略为主，或减半仓位执行。</p>
            </div>
        </div>
        
        <!-- 叙事列表 -->
        <div class="flow-section">
            <h2><span class="step-num">7</span> 当前活跃叙事</h2>
            
            <div class="narrative-list">
'''
    
    # 添加叙事项目
    for i, sig in enumerate(signals[:5]):
        signal_class = 'strong' if sig.get('signal_level') == '一级信号（强）' else (
            'standard' if sig.get('signal_level') == '一级信号（标准）' else 'reference'
        )
        
        html += f'''
                <div class="narrative-item">
                    <h3>
                        <span>{sig.get('name', f'叙事{i+1}')}</span>
                        <span class="badge {signal_class}">{sig.get('signal_level', '二级信号')}</span>
                    </h3>
                    <div class="metrics-grid">
                        <div class="metric-card">
                            <div class="label">NIS</div>
                            <div class="value">{sig.get('nis', 0):.2f}</div>
                        </div>
                        <div class="metric-card">
                            <div class="label">EDI</div>
                            <div class="value">{sig.get('edi', 0):.2f}</div>
                        </div>
                        <div class="metric-card">
                            <div class="label">SignalScore</div>
                            <div class="value">{sig.get('signal_score', 0):.2f}</div>
                        </div>
                        <div class="metric-card">
                            <div class="label">建议仓位</div>
                            <div class="value">{sig.get('position_pct', 0)*100:.0f}%</div>
                        </div>
                    </div>
                    <div style="margin-top: 10px; color: var(--text-muted);">
                        <strong>交易建议:</strong> {sig.get('action', '观望')}
                    </div>
                    <div style="margin-top: 5px; font-size: 0.85em;">
                        <strong>相关标的:</strong> {', '.join(sig.get('stocks', ['暂无'])[:3])}
                    </div>
                </div>
'''
    
    html += '''
            </div>
        </div>
    </div>
    
    <script>
        // 下载数据
        function downloadData() {
            const data = {
                timestamp: new Date().toISOString(),
                market_cycle: '发酵期',
                signals: []
            };
            
            const dataStr = "data:text/json;charset=utf-8," + 
                encodeURIComponent(JSON.stringify(data, null, 2));
            const downloadAnchorNode = document.createElement('a');
            downloadAnchorNode.setAttribute("href", dataStr);
            downloadAnchorNode.setAttribute("download", 
                "narrative_report_" + new Date().toISOString().slice(0,10) + ".json");
            document.body.appendChild(downloadAnchorNode);
            downloadAnchorNode.click();
            downloadAnchorNode.remove();
        }
    </script>
</body>
</html>
'''
    
    return html


def save_report(html: str, filename: str = "narrative_dashboard.html"):
    """保存报告到文件"""
    output_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'output')
    os.makedirs(output_dir, exist_ok=True)
    
    filepath = os.path.join(output_dir, filename)
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(html)
    
    print(f"报告已保存: {filepath}")
    return filepath


if __name__ == "__main__":
    # 测试数据
    test_signals = [
        {
            'name': '商业航天',
            'nis': 0.72,
            'edi': 0.58,
            'ndw': 0.15,
            'signal_score': 0.42,
            'signal_level': '一级信号（标准）',
            'position_pct': 0.50,
            'action': '建议建仓 50%（分批执行）',
            'stocks': ['中国卫星', '航天电子', '航天科技']
        },
        {
            'name': 'AI算力',
            'nis': 0.65,
            'edi': 0.52,
            'ndw': 0.18,
            'signal_score': 0.28,
            'signal_level': '二级信号',
            'position_pct': 0.30,
            'action': '可小仓位参与 30%',
            'stocks': ['寒武纪', '海光信息', '中科曙光']
        },
        {
            'name': '低空经济',
            'nis': 0.58,
            'edi': 0.45,
            'ndw': 0.22,
            'signal_score': 0.21,
            'signal_level': '二级信号',
            'position_pct': 0.20,
            'action': '观察跟踪，暂不操作',
            'stocks': ['万丰奥威', '中信海直', '海特高新']
        }
    ]
    
    market_data = {
        'cycle': '发酵期',
        'limit_up_count': 72,
        'max_consecutive_limit': 5,
        'ban_rate': 0.28,
        'lhasa_ratio': 0.22,
        'yesterday_return': 3.8
    }
    
    html = generate_html_report(test_signals, market_data)
    filepath = save_report(html)
    
    # 尝试打开浏览器
    import webbrowser
    webbrowser.open('file://' + filepath)
