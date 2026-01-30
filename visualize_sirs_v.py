# -*- coding: utf-8 -*-
"""
SIRS-V 叙事传播可视化
========================
生成 HTML 可视化报告，展示：
1. SIRS-V 钟形曲线（每个叙事的阶段位置）
2. β/γ 参数详情
3. 买卖时机指示
"""

import sys
import io

# 安全设置 UTF-8
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
elif hasattr(sys.stdout, 'buffer'):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

import os
import json
from datetime import datetime
from typing import List, Dict
import webbrowser


def generate_sirs_v_html(narratives: List[Dict], output_file: str = "sirs_v_report.html") -> str:
    """
    生成 SIRS-V 可视化 HTML 报告
    
    参数:
        narratives: 叙事列表，每个包含 SIRS-V 指标
        output_file: 输出文件名
    
    返回: 文件路径
    """
    
    # 准备叙事数据
    narrative_data = []
    for narr in narratives:
        narrative_data.append({
            'name': narr.get('name', '未命名'),
            'stage': narr.get('stage', '未知'),
            'position': narr.get('position', 0.5),  # 钟形曲线位置
            'beta': narr.get('beta', 0),
            'gamma': narr.get('gamma', 0),
            'R0': narr.get('R0', 1),
            'action': narr.get('action', ''),
            'description': narr.get('description', ''),
            'score': narr.get('score', 0),
            'stocks': narr.get('stocks', []),
            'news_heat': narr.get('news_heat', 0),
            'social_heat': narr.get('social_heat', 0),
        })
    
    narrative_json = json.dumps(narrative_data, ensure_ascii=False)
    
    html_content = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>SIRS-V 叙事传播模型 | Narrative Hunter</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        :root {{
            --bg-primary: #0a0f1c;
            --bg-secondary: #141b2d;
            --bg-card: #1a2238;
            --text-primary: #e4e6eb;
            --text-secondary: #8b949e;
            --accent-green: #00d9a5;
            --accent-red: #ff6b6b;
            --accent-blue: #4dabf7;
            --accent-yellow: #ffd43b;
            --accent-purple: #da77f2;
        }}
        
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        
        body {{
            font-family: 'Segoe UI', 'Microsoft YaHei', sans-serif;
            background: var(--bg-primary);
            color: var(--text-primary);
            min-height: 100vh;
            padding: 20px;
        }}
        
        .container {{
            max-width: 1400px;
            margin: 0 auto;
        }}
        
        /* Header */
        .header {{
            text-align: center;
            margin-bottom: 40px;
            padding: 30px;
            background: linear-gradient(135deg, var(--bg-secondary), var(--bg-card));
            border-radius: 16px;
            border: 1px solid rgba(255,255,255,0.1);
        }}
        
        .header h1 {{
            font-size: 2.5em;
            background: linear-gradient(90deg, var(--accent-green), var(--accent-blue));
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            margin-bottom: 10px;
        }}
        
        .header .subtitle {{
            color: var(--text-secondary);
            font-size: 1.1em;
        }}
        
        .header .timestamp {{
            margin-top: 15px;
            color: var(--accent-yellow);
            font-size: 0.9em;
        }}
        
        /* Action Buttons */
        .action-bar {{
            display: flex;
            justify-content: center;
            gap: 15px;
            margin-top: 20px;
            flex-wrap: wrap;
        }}
        
        .action-btn {{
            padding: 12px 24px;
            border: none;
            border-radius: 8px;
            font-size: 1em;
            font-weight: bold;
            cursor: pointer;
            transition: all 0.2s;
            display: flex;
            align-items: center;
            gap: 8px;
        }}
        
        .action-btn:hover {{
            transform: translateY(-2px);
            box-shadow: 0 4px 12px rgba(0,0,0,0.3);
        }}
        
        .btn-refresh {{
            background: var(--accent-blue);
            color: #fff;
        }}
        
        .btn-export {{
            background: var(--accent-green);
            color: #000;
        }}
        
        .btn-settings {{
            background: var(--bg-secondary);
            color: var(--text-primary);
            border: 1px solid rgba(255,255,255,0.2);
        }}
        
        /* Data Stats */
        .data-stats {{
            display: flex;
            justify-content: center;
            gap: 30px;
            margin-top: 15px;
            flex-wrap: wrap;
        }}
        
        .stat-item {{
            display: flex;
            align-items: center;
            gap: 8px;
            color: var(--text-secondary);
            font-size: 0.9em;
        }}
        
        .stat-value {{
            color: var(--accent-green);
            font-weight: bold;
        }}
        
        /* Update Timer */
        .update-timer {{
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 8px;
            margin-top: 15px;
            color: var(--text-secondary);
            font-size: 0.85em;
        }}
        
        .timer-dot {{
            width: 8px;
            height: 8px;
            background: var(--accent-green);
            border-radius: 50%;
            animation: pulse 2s infinite;
        }}
        
        @keyframes pulse {{
            0%, 100% {{ opacity: 1; }}
            50% {{ opacity: 0.5; }}
        }}
        
        /* SIRS-V Explanation */
        .explanation {{
            background: var(--bg-card);
            border-radius: 12px;
            padding: 25px;
            margin-bottom: 30px;
            border-left: 4px solid var(--accent-blue);
        }}
        
        .explanation h2 {{
            color: var(--accent-blue);
            margin-bottom: 15px;
        }}
        
        .formula {{
            background: var(--bg-secondary);
            padding: 15px 20px;
            border-radius: 8px;
            font-family: 'Consolas', monospace;
            margin: 15px 0;
        }}
        
        .formula .var {{
            color: var(--accent-green);
            font-weight: bold;
        }}
        
        /* Stage Legend */
        .stage-legend {{
            display: flex;
            flex-wrap: wrap;
            gap: 15px;
            margin: 20px 0;
        }}
        
        .stage-item {{
            display: flex;
            align-items: center;
            gap: 8px;
            padding: 8px 16px;
            background: var(--bg-secondary);
            border-radius: 20px;
            font-size: 0.9em;
        }}
        
        .stage-dot {{
            width: 12px;
            height: 12px;
            border-radius: 50%;
        }}
        
        .stage-incubation {{ background: #6c757d; }}
        .stage-early {{ background: var(--accent-green); }}
        .stage-explosion {{ background: var(--accent-yellow); }}
        .stage-peak {{ background: var(--accent-red); }}
        .stage-dormant {{ background: var(--accent-blue); }}
        .stage-decline {{ background: #495057; }}
        
        /* Bell Curve Chart */
        .chart-container {{
            background: var(--bg-card);
            border-radius: 16px;
            padding: 30px;
            margin-bottom: 30px;
            position: relative;
        }}
        
        .chart-container h2 {{
            color: var(--text-primary);
            margin-bottom: 20px;
            display: flex;
            align-items: center;
            gap: 10px;
        }}
        
        #bellCurveChart {{
            max-height: 400px;
        }}
        
        /* Narrative Cards */
        .narratives-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(400px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }}
        
        .narrative-card {{
            background: var(--bg-card);
            border-radius: 16px;
            padding: 25px;
            border: 1px solid rgba(255,255,255,0.1);
            transition: transform 0.2s, box-shadow 0.2s;
        }}
        
        .narrative-card:hover {{
            transform: translateY(-5px);
            box-shadow: 0 10px 30px rgba(0,0,0,0.3);
        }}
        
        .card-header {{
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            margin-bottom: 20px;
        }}
        
        .narrative-name {{
            font-size: 1.3em;
            font-weight: bold;
            color: var(--text-primary);
        }}
        
        .stage-badge {{
            padding: 6px 14px;
            border-radius: 20px;
            font-size: 0.85em;
            font-weight: bold;
        }}
        
        .stage-badge.incubation {{ background: rgba(108,117,125,0.3); color: #adb5bd; }}
        .stage-badge.early {{ background: rgba(0,217,165,0.2); color: var(--accent-green); }}
        .stage-badge.explosion {{ background: rgba(255,212,59,0.2); color: var(--accent-yellow); }}
        .stage-badge.peak {{ background: rgba(255,107,107,0.2); color: var(--accent-red); }}
        .stage-badge.dormant {{ background: rgba(77,171,247,0.2); color: var(--accent-blue); }}
        .stage-badge.decline {{ background: rgba(73,80,87,0.3); color: #6c757d; }}
        
        .action-badge {{
            display: inline-block;
            padding: 8px 16px;
            border-radius: 8px;
            font-weight: bold;
            margin: 10px 0;
        }}
        
        .action-buy {{ background: var(--accent-green); color: #000; }}
        .action-sell {{ background: var(--accent-red); color: #fff; }}
        .action-hold {{ background: var(--accent-yellow); color: #000; }}
        .action-watch {{ background: var(--accent-blue); color: #fff; }}
        .action-avoid {{ background: #495057; color: #fff; }}
        
        /* Metrics Grid */
        .metrics-grid {{
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 15px;
            margin: 20px 0;
        }}
        
        .metric-box {{
            background: var(--bg-secondary);
            padding: 15px;
            border-radius: 10px;
            text-align: center;
        }}
        
        .metric-label {{
            color: var(--text-secondary);
            font-size: 0.85em;
            margin-bottom: 5px;
        }}
        
        .metric-value {{
            font-size: 1.5em;
            font-weight: bold;
        }}
        
        .metric-value.beta {{ color: var(--accent-green); }}
        .metric-value.gamma {{ color: var(--accent-red); }}
        .metric-value.r0 {{ color: var(--accent-purple); }}
        
        /* Progress Bar for Position */
        .position-bar {{
            margin-top: 20px;
        }}
        
        .position-bar-label {{
            display: flex;
            justify-content: space-between;
            font-size: 0.8em;
            color: var(--text-secondary);
            margin-bottom: 8px;
        }}
        
        .position-track {{
            height: 8px;
            background: var(--bg-secondary);
            border-radius: 4px;
            position: relative;
            overflow: hidden;
        }}
        
        .position-fill {{
            height: 100%;
            background: linear-gradient(90deg, var(--accent-green) 0%, var(--accent-yellow) 50%, var(--accent-red) 100%);
            border-radius: 4px;
            transition: width 0.5s ease;
        }}
        
        .position-marker {{
            position: absolute;
            top: -4px;
            width: 16px;
            height: 16px;
            background: #fff;
            border-radius: 50%;
            transform: translateX(-50%);
            box-shadow: 0 2px 8px rgba(0,0,0,0.3);
        }}
        
        /* Stocks List */
        .stocks-section {{
            margin-top: 20px;
            padding-top: 15px;
            border-top: 1px solid rgba(255,255,255,0.1);
        }}
        
        .stocks-title {{
            color: var(--text-secondary);
            font-size: 0.9em;
            margin-bottom: 10px;
        }}
        
        .stock-tags {{
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
        }}
        
        .stock-tag {{
            background: var(--bg-secondary);
            padding: 6px 12px;
            border-radius: 6px;
            font-size: 0.85em;
            display: flex;
            align-items: center;
            gap: 6px;
        }}
        
        .stock-change {{
            font-weight: bold;
        }}
        
        .stock-change.up {{ color: var(--accent-red); }}
        .stock-change.down {{ color: var(--accent-green); }}
        
        /* Description */
        .description {{
            color: var(--text-secondary);
            font-size: 0.95em;
            line-height: 1.6;
            margin-top: 15px;
            padding: 12px;
            background: var(--bg-secondary);
            border-radius: 8px;
        }}
        
        /* Footer */
        .footer {{
            text-align: center;
            padding: 20px;
            color: var(--text-secondary);
            font-size: 0.9em;
        }}
        
        /* Responsive */
        @media (max-width: 768px) {{
            .narratives-grid {{
                grid-template-columns: 1fr;
            }}
            .metrics-grid {{
                grid-template-columns: repeat(2, 1fr);
            }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <!-- Header -->
        <div class="header">
            <h1>🦠 SIRS-V 叙事传播模型</h1>
            <p class="subtitle">基于病毒传播动力学的A股叙事追踪系统</p>
            <p class="timestamp">📅 生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
            
            <!-- Data Stats -->
            <div class="data-stats">
                <div class="stat-item">
                    📊 叙事数量: <span class="stat-value" id="narrativeCount">{len(narratives)}</span>
                </div>
                <div class="stat-item">
                    🟢 买入信号: <span class="stat-value" id="buyCount">{len([n for n in narratives if '买入' in n.get('action', '')])}</span>
                </div>
                <div class="stat-item">
                    🔴 卖出信号: <span class="stat-value" id="sellCount">{len([n for n in narratives if '卖出' in n.get('action', '')])}</span>
                </div>
                <div class="stat-item">
                    🟡 观察中: <span class="stat-value" id="watchCount">{len([n for n in narratives if '观察' in n.get('action', '') or '等待' in n.get('action', '')])}</span>
                </div>
            </div>
            
            <!-- Action Buttons -->
            <div class="action-bar">
                <button class="action-btn btn-refresh" onclick="location.reload()">
                    🔄 刷新页面
                </button>
                <button class="action-btn btn-export" onclick="exportReport()">
                    📥 导出报告
                </button>
                <button class="action-btn btn-settings" onclick="toggleSettings()">
                    ⚙️ 参数设置
                </button>
            </div>
            
            <!-- Update Timer -->
            <div class="update-timer">
                <span class="timer-dot"></span>
                <span>数据更新于 {datetime.now().strftime('%H:%M:%S')} | 建议交易时段内每30分钟刷新</span>
            </div>
        </div>
        
        <!-- Explanation -->
        <div class="explanation">
            <h2>📖 模型说明</h2>
            <p>SIRS-V 模型将股市叙事类比为病毒传播，通过计算<b>感染率(β)</b>和<b>康复率(γ)</b>来判断叙事所处阶段和最佳交易时机。</p>
            
            <div class="formula">
                <span class="var">β</span> (感染率) = 新闻热度×0.4 + 雪球关注×0.4 + 人气排名×0.2<br>
                <span class="var">γ</span> (康复率) = 龙虎榜卖压×0.5 + 获利盘压力×0.5<br>
                <span class="var">R0</span> (基本再生数) = β / γ &nbsp; <b>| R0 > 1 表示叙事正在扩散</b>
            </div>
            
            <div class="stage-legend">
                <div class="stage-item"><span class="stage-dot stage-incubation"></span> 潜伏期 (观察)</div>
                <div class="stage-item"><span class="stage-dot stage-early"></span> 早期扩散 (★买入★)</div>
                <div class="stage-item"><span class="stage-dot stage-explosion"></span> 爆发期 (持有/减仓)</div>
                <div class="stage-item"><span class="stage-dot stage-peak"></span> 爆发顶部 (★卖出★)</div>
                <div class="stage-item"><span class="stage-dot stage-dormant"></span> 休眠期 (等待二波)</div>
                <div class="stage-item"><span class="stage-dot stage-decline"></span> 衰退期 (回避)</div>
            </div>
        </div>
        
        <!-- Bell Curve Chart -->
        <div class="chart-container">
            <h2>📈 叙事生命周期曲线</h2>
            <canvas id="bellCurveChart"></canvas>
        </div>
        
        <!-- Narrative Cards -->
        <div class="narratives-grid" id="narrativeCards">
            <!-- Cards will be generated by JavaScript -->
        </div>
        
        <!-- Footer -->
        <div class="footer">
            <p>Narrative Hunter | SIRS-V Engine v1.0 | Powered by AkShare + Doubao LLM</p>
        </div>
    </div>
    
    <script>
        // Narrative Data
        const narratives = {narrative_json};
        
        // Generate Bell Curve Data
        function gaussianCurve(x, mean = 0.5, sigma = 0.18) {{
            return Math.exp(-Math.pow(x - mean, 2) / (2 * Math.pow(sigma, 2)));
        }}
        
        // Create Bell Curve Chart
        const ctx = document.getElementById('bellCurveChart').getContext('2d');
        
        // Generate curve points
        const curvePoints = [];
        const labels = [];
        for (let x = 0; x <= 1; x += 0.02) {{
            curvePoints.push(gaussianCurve(x));
            labels.push(x.toFixed(2));
        }}
        
        // Prepare narrative markers
        const narrativeMarkers = narratives.map((n, i) => ({{
            x: n.position,
            y: gaussianCurve(n.position),
            name: n.name
        }}));
        
        // Stage colors
        function getStageColor(stage) {{
            const colors = {{
                '潜伏期': '#6c757d',
                '早期扩散': '#00d9a5',
                '爆发期': '#ffd43b',
                '爆发顶部': '#ff6b6b',
                '休眠期': '#4dabf7',
                '衰退期': '#495057'
            }};
            return colors[stage] || '#888';
        }}
        
        const bellChart = new Chart(ctx, {{
            type: 'line',
            data: {{
                labels: labels,
                datasets: [
                    {{
                        label: '叙事强度曲线',
                        data: curvePoints,
                        borderColor: 'rgba(77, 171, 247, 0.8)',
                        backgroundColor: 'rgba(77, 171, 247, 0.1)',
                        fill: true,
                        tension: 0.4,
                        pointRadius: 0
                    }},
                    ...narratives.map((n, i) => ({{
                        label: n.name,
                        data: [{{x: n.position, y: gaussianCurve(n.position)}}],
                        backgroundColor: getStageColor(n.stage),
                        borderColor: '#fff',
                        borderWidth: 2,
                        pointRadius: 12,
                        pointHoverRadius: 15,
                        showLine: false
                    }}))
                ]
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: false,
                scales: {{
                    x: {{
                        type: 'linear',
                        min: 0,
                        max: 1,
                        title: {{
                            display: true,
                            text: '叙事生命周期 →',
                            color: '#8b949e'
                        }},
                        ticks: {{
                            callback: function(value) {{
                                const stages = {{0: '潜伏', 0.25: '早期扩散', 0.5: '爆发', 0.75: '顶部', 1: '衰退'}};
                                return stages[value] || '';
                            }},
                            color: '#8b949e'
                        }},
                        grid: {{ color: 'rgba(255,255,255,0.05)' }}
                    }},
                    y: {{
                        min: 0,
                        max: 1.2,
                        title: {{
                            display: true,
                            text: '热度强度',
                            color: '#8b949e'
                        }},
                        ticks: {{ color: '#8b949e' }},
                        grid: {{ color: 'rgba(255,255,255,0.05)' }}
                    }}
                }},
                plugins: {{
                    legend: {{
                        position: 'top',
                        labels: {{ color: '#e4e6eb' }}
                    }},
                    tooltip: {{
                        callbacks: {{
                            label: function(context) {{
                                if (context.datasetIndex === 0) return null;
                                const n = narratives[context.datasetIndex - 1];
                                return `${{n.name}}: ${{n.stage}} | R0=${{n.R0.toFixed(2)}}`;
                            }}
                        }}
                    }}
                }}
            }}
        }});
        
        // Generate Narrative Cards
        function getActionClass(action) {{
            if (action.includes('买入')) return 'action-buy';
            if (action.includes('卖出')) return 'action-sell';
            if (action.includes('持有') || action.includes('减仓')) return 'action-hold';
            if (action.includes('等待')) return 'action-watch';
            return 'action-avoid';
        }}
        
        function getStageClass(stage) {{
            const classes = {{
                '潜伏期': 'incubation',
                '早期扩散': 'early',
                '爆发期': 'explosion',
                '爆发顶部': 'peak',
                '休眠期': 'dormant',
                '衰退期': 'decline'
            }};
            return classes[stage] || 'incubation';
        }}
        
        const cardsContainer = document.getElementById('narrativeCards');
        
        narratives.forEach(n => {{
            const stocksHtml = n.stocks.slice(0, 5).map(s => `
                <span class="stock-tag">
                    ${{s.name || s}}
                    ${{s.change_pct !== undefined ? `<span class="stock-change ${{s.change_pct >= 0 ? 'up' : 'down'}}">${{s.change_pct >= 0 ? '+' : ''}}${{s.change_pct.toFixed(1)}}%</span>` : ''}}
                </span>
            `).join('');
            
            const card = document.createElement('div');
            card.className = 'narrative-card';
            card.innerHTML = `
                <div class="card-header">
                    <span class="narrative-name">${{n.name}}</span>
                    <span class="stage-badge ${{getStageClass(n.stage)}}">${{n.stage}}</span>
                </div>
                
                <span class="action-badge ${{getActionClass(n.action)}}">${{n.action}}</span>
                
                <div class="metrics-grid">
                    <div class="metric-box">
                        <div class="metric-label">β 感染率</div>
                        <div class="metric-value beta">${{n.beta.toFixed(3)}}</div>
                    </div>
                    <div class="metric-box">
                        <div class="metric-label">γ 康复率</div>
                        <div class="metric-value gamma">${{n.gamma.toFixed(3)}}</div>
                    </div>
                    <div class="metric-box">
                        <div class="metric-label">R0 再生数</div>
                        <div class="metric-value r0">${{n.R0.toFixed(2)}}</div>
                    </div>
                </div>
                
                <div class="position-bar">
                    <div class="position-bar-label">
                        <span>潜伏期</span>
                        <span>爆发期</span>
                        <span>衰退期</span>
                    </div>
                    <div class="position-track">
                        <div class="position-fill" style="width: 100%"></div>
                        <div class="position-marker" style="left: ${{n.position * 100}}%"></div>
                    </div>
                </div>
                
                ${{n.stocks.length > 0 ? `
                <div class="stocks-section">
                    <div class="stocks-title">📊 候选股票</div>
                    <div class="stock-tags">${{stocksHtml}}</div>
                </div>
                ` : ''}}
                
                <div class="description">${{n.description}}</div>
            `;
            
            cardsContainer.appendChild(card);
        }});
        
        // Export Report Function
        function exportReport() {{
            const reportData = {{
                timestamp: '{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}',
                narratives: narratives.map(n => ({{
                    name: n.name,
                    stage: n.stage,
                    action: n.action,
                    beta: n.beta,
                    gamma: n.gamma,
                    R0: n.R0,
                    score: n.score,
                    stocks: n.stocks
                }}))
            }};
            
            const blob = new Blob([JSON.stringify(reportData, null, 2)], {{type: 'application/json'}});
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = 'sirs_v_report_' + new Date().toISOString().slice(0,10) + '.json';
            a.click();
            URL.revokeObjectURL(url);
        }}
        
        // Settings Panel (placeholder)
        let settingsVisible = false;
        function toggleSettings() {{
            alert('参数设置功能开发中...\\n\\n当前参数:\\n- β权重: 新闻0.4, 社交0.4, 排名0.2\\n- γ权重: 龙虎榜0.5, 获利盘0.5\\n- 买入阈值: R0 > 1.5 且涨幅 < 8%');
        }}
        
        // Auto-refresh countdown (optional)
        let refreshInterval = 30 * 60; // 30 minutes
        function updateTimer() {{
            const timerEl = document.querySelector('.update-timer span:last-child');
            if (timerEl) {{
                const now = new Date();
                timerEl.textContent = `数据更新于 ${{now.toLocaleTimeString()}} | 建议交易时段内每30分钟刷新`;
            }}
        }}
    </script>
</body>
</html>'''
    
    # 写入文件
    output_path = os.path.join(os.path.dirname(__file__), output_file)
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    print(f"✅ 可视化报告已生成: {output_path}")
    return output_path


def open_report(file_path: str):
    """在浏览器中打开报告"""
    webbrowser.open(f'file:///{os.path.abspath(file_path)}')


# ==================== 测试入口 ====================

if __name__ == "__main__":
    # 模拟叙事数据
    test_narratives = [
        {
            'name': 'AI多模态算力升级',
            'stage': '早期扩散',
            'position': 0.35,
            'beta': 0.45,
            'gamma': 0.15,
            'R0': 3.0,
            'action': '✅ 买入',
            'description': '传播加速 | β=0.45 > γ=0.15, R0=3.0 | 最佳买点！',
            'score': 75,
            'stocks': [
                {'name': '寒武纪', 'change_pct': 5.2},
                {'name': '海光信息', 'change_pct': 3.8},
                {'name': '中科曙光', 'change_pct': 2.1},
            ],
            'news_heat': 0.8,
            'social_heat': 0.6,
        },
        {
            'name': '商业航天星座布局',
            'stage': '爆发期',
            'position': 0.65,
            'beta': 0.55,
            'gamma': 0.35,
            'R0': 1.57,
            'action': '⚠️ 持有/减仓',
            'description': '全面爆发 | 热度接近峰值，注意止盈',
            'score': 82,
            'stocks': [
                {'name': '中国卫星', 'change_pct': 8.5},
                {'name': '航天电子', 'change_pct': 6.2},
            ],
            'news_heat': 0.9,
            'social_heat': 0.85,
        },
        {
            'name': '固态电池量产',
            'stage': '潜伏期',
            'position': 0.15,
            'beta': 0.20,
            'gamma': 0.12,
            'R0': 1.67,
            'action': '🟡 观察',
            'description': '叙事萌芽 | 等待催化剂',
            'score': 55,
            'stocks': [
                {'name': '宁德时代', 'change_pct': 1.2},
            ],
            'news_heat': 0.3,
            'social_heat': 0.2,
        },
        {
            'name': '白酒消费复苏',
            'stage': '休眠期',
            'position': 0.88,
            'beta': 0.15,
            'gamma': 0.18,
            'R0': 0.83,
            'action': '🔵 等待二波',
            'description': '缩量横盘 | 筹码锁定中，关注新催化剂',
            'score': 48,
            'stocks': [
                {'name': '贵州茅台', 'change_pct': -0.5},
                {'name': '五粮液', 'change_pct': 0.3},
            ],
            'news_heat': 0.2,
            'social_heat': 0.4,
        },
    ]
    
    print("=" * 60)
    print("🎨 生成 SIRS-V 可视化报告")
    print("=" * 60)
    
    report_path = generate_sirs_v_html(test_narratives)
    
    print("\n是否在浏览器中打开? (y/n): ", end="")
    try:
        if input().lower() == 'y':
            open_report(report_path)
    except:
        pass
