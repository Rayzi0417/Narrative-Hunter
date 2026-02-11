# -*- coding: utf-8 -*-
"""
叙事猎人 Streamlit 交互界面
============================
提供完整的可视化交互界面, 集成所有分析模块。

启动: streamlit run src/streamlit_app.py
"""

import sys
import os

# 路径设置
SRC_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SRC_DIR)
sys.path.insert(0, SRC_DIR)
sys.path.insert(0, ROOT_DIR)

# 网络配置
try:
    import network_config
except:
    pass

import streamlit as st
import pandas as pd
import json
from datetime import datetime, timedelta
from typing import Dict, List

# ==================== 页面配置 ====================

st.set_page_config(
    page_title="叙事猎人 Narrative Hunter",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==================== 自定义样式 ====================

st.markdown("""
<style>
    .main-header {
        font-size: 2rem;
        font-weight: 700;
        color: #1f77b4;
        margin-bottom: 0.5rem;
    }
    .metric-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1rem;
        border-radius: 0.75rem;
        color: white;
    }
    .positive { color: #ff4444; font-weight: bold; }
    .negative { color: #00c853; font-weight: bold; }
    .stMetric > div { background-color: #f8f9fa; border-radius: 0.5rem; padding: 0.5rem; }
    div[data-testid="stSidebar"] { background-color: #1a1a2e; }
    div[data-testid="stSidebar"] .stMarkdown { color: #e0e0e0; }
</style>
""", unsafe_allow_html=True)


# ==================== 数据加载工具 ====================

@st.cache_resource
def get_data_cache():
    """获取数据缓存实例"""
    from data_cache import DataCache
    return DataCache()


@st.cache_resource
def get_portfolio_tracker():
    """获取持仓跟踪器"""
    from portfolio_tracker import PortfolioTracker
    return PortfolioTracker()


def load_latest_report() -> Dict:
    """加载最新的每日报告"""
    output_dir = os.path.join(SRC_DIR, 'output')
    if not os.path.exists(output_dir):
        return {}
    
    reports = sorted([f for f in os.listdir(output_dir) if f.startswith('daily_report_')],
                     reverse=True)
    if reports:
        filepath = os.path.join(output_dir, reports[0])
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}


# ==================== 侧边栏 ====================

def render_sidebar():
    """渲染侧边栏"""
    st.sidebar.markdown("## 🎯 叙事猎人")
    st.sidebar.markdown(f"📅 {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    
    page = st.sidebar.radio(
        "导航",
        ["📊 仪表盘", "💼 模拟持仓", "🔍 叙事分析", "🔥 引爆点监控",
         "🏆 龙头识别", "🌐 社交媒体", "🐉 龙回头扫描", "🌏 全球简报", "⚙️ 系统设置"],
        index=0
    )
    
    st.sidebar.markdown("---")
    st.sidebar.markdown("### 快捷操作")
    
    if st.sidebar.button("🔄 更新持仓价格", use_container_width=True):
        with st.spinner("正在获取最新价格..."):
            tracker = get_portfolio_tracker()
            prices = tracker.fetch_realtime_prices()
            tracker.update_positions_with_prices(prices)
            st.sidebar.success("价格已更新!")
            st.rerun()
    
    if st.sidebar.button("📸 保存每日快照", use_container_width=True):
        tracker = get_portfolio_tracker()
        tracker.take_daily_snapshot()
        st.sidebar.success("快照已保存!")
    
    st.sidebar.markdown("---")
    st.sidebar.markdown("### 系统状态")
    
    # LLM 状态
    try:
        import requests
        r = requests.get("http://localhost:11434/api/tags", timeout=2)
        if r.status_code == 200:
            models = r.json().get('models', [])
            model_names = [m['name'] for m in models]
            st.sidebar.markdown(f"🟢 LLM: Ollama ({', '.join(model_names[:2])})")
        else:
            st.sidebar.markdown("🟡 LLM: Ollama (响应异常)")
    except:
        st.sidebar.markdown("🔴 LLM: Ollama 未运行")
    
    # 数据缓存状态
    cache = get_data_cache()
    stats = cache.get_cache_stats()
    st.sidebar.markdown(f"💾 缓存: {sum(v for k,v in stats.items() if isinstance(v, int))} 条记录")
    
    return page


# ==================== 仪表盘页面 ====================

def render_dashboard():
    """渲染主仪表盘"""
    st.markdown("# 📊 叙事猎人 Dashboard")
    st.markdown(f"*{datetime.now().strftime('%Y年%m月%d日 %H:%M')} | "
                f"{'交易时段' if 9 <= datetime.now().hour < 16 else '非交易时段'}*")
    
    # --- 账户概览 ---
    tracker = get_portfolio_tracker()
    
    col1, col2, col3, col4, col5 = st.columns(5)
    
    total_value = tracker.total_value
    pnl = total_value - tracker.initial_capital
    pnl_pct = (pnl / tracker.initial_capital) * 100 if tracker.initial_capital > 0 else 0
    pos_ratio = tracker.position_ratio * 100
    
    col1.metric("总资产", f"¥{total_value:,.0f}", f"{pnl:+,.0f}")
    col2.metric("收益率", f"{pnl_pct:+.2f}%")
    col3.metric("现金", f"¥{tracker.cash:,.0f}")
    col4.metric("仓位比例", f"{pos_ratio:.1f}%")
    col5.metric("持仓数", f"{tracker.position_count}")
    
    st.markdown("---")
    
    # --- 持仓概览 + 最新报告 ---
    left_col, right_col = st.columns([3, 2])
    
    with left_col:
        st.markdown("### 当前持仓")
        positions = tracker.positions
        if positions:
            rows = []
            for code, pos in positions.items():
                pnl_pct = (pos['current_price'] / pos['avg_cost'] - 1) * 100 if pos['avg_cost'] > 0 else 0
                mv = pos['shares'] * pos['current_price']
                rows.append({
                    '股票': f"{pos['stock_name']}",
                    '代码': code,
                    '叙事': pos.get('narrative', ''),
                    '股数': pos['shares'],
                    '成本': f"{pos['avg_cost']:.2f}",
                    '现价': f"{pos['current_price']:.2f}",
                    '盈亏%': f"{pnl_pct:+.1f}%",
                    '市值': f"¥{mv:,.0f}",
                    '建仓日': pos['entry_date']
                })
            
            df = pd.DataFrame(rows)
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.info("当前空仓，可在 [模拟持仓] 页面建仓")
    
    with right_col:
        st.markdown("### 风控预警")
        alerts = tracker.check_risk_alerts()
        if alerts:
            for a in alerts:
                icon = {'hard_stop': '🔴', 'time_stop': '⏰', 'ndw_danger': '🔴',
                        'ndw_warning': '🟠', 'trailing_stop': '📉',
                        'stage_stop': '⚠️', 'target_profit': '🎯'}.get(a['type'], '❓')
                st.warning(f"{icon} **{a['name']}**: {a['reason']}")
        else:
            st.success("✅ 所有持仓状态正常")
        
        # 绩效历史
        st.markdown("### 绩效曲线")
        cache = get_data_cache()
        snapshots = cache.get_snapshots(tracker.account_id, days=30)
        if snapshots:
            chart_data = pd.DataFrame([
                {'日期': s['snapshot_date'], '总资产': s['total_value'], '收益率%': s['total_pnl_pct']}
                for s in snapshots
            ])
            chart_data['日期'] = pd.to_datetime(chart_data['日期'])
            chart_data = chart_data.set_index('日期')
            st.line_chart(chart_data['收益率%'])
        else:
            st.info("暂无历史快照")
    
    # --- 最新分析报告摘要 ---
    st.markdown("---")
    st.markdown("### 最新分析报告")
    
    report = load_latest_report()
    if report:
        st.markdown(f"*报告日期: {report.get('date', '?')}*")
        
        for phase_name, phase_data in report.get('phases', {}).items():
            phase_label = {'pre': '🌅 盘前', 'market': '📈 盘中', 'post': '🌙 盘后'}.get(phase_name, phase_name)
            
            if isinstance(phase_data, dict) and 'modules' in phase_data:
                modules = phase_data['modules']
                with st.expander(f"{phase_label} ({len(modules)} 模块)", expanded=False):
                    for mod_name, mod_data in modules.items():
                        if isinstance(mod_data, dict):
                            status = "✅" if mod_data.get('status') == 'ok' else "❌"
                            st.markdown(f"**{status} {mod_name}**")
                            # 显示关键数据
                            for k, v in mod_data.items():
                                if k not in ['status', 'error'] and not isinstance(v, (list, dict)):
                                    st.text(f"  {k}: {v}")
    else:
        st.info("暂无分析报告，请运行 `python src/daily_runner.py --mode all` 生成报告")


# ==================== 模拟持仓页面 ====================

def render_portfolio():
    """渲染模拟持仓页面"""
    st.markdown("# 💼 模拟持仓管理")
    
    tracker = get_portfolio_tracker()
    
    # --- 手动建仓表单 ---
    with st.expander("➕ 手动建仓", expanded=False):
        col1, col2, col3 = st.columns(3)
        with col1:
            buy_code = st.text_input("股票代码", placeholder="600118")
            buy_name = st.text_input("股票名称", placeholder="中国卫星")
        with col2:
            buy_price = st.number_input("买入价格", min_value=0.01, value=10.0, step=0.01)
            buy_amount = st.number_input("买入金额", min_value=1000, value=50000, step=1000)
        with col3:
            buy_narrative = st.text_input("所属叙事", placeholder="商业航天")
            buy_reason = st.text_input("买入理由", placeholder="发酵期, 信号强")
        
        if st.button("执行买入", type="primary"):
            if buy_code and buy_name and buy_price > 0 and buy_amount > 0:
                success = tracker.buy(
                    code=buy_code, name=buy_name, price=buy_price,
                    amount=buy_amount, narrative=buy_narrative, reason=buy_reason
                )
                if success:
                    st.success(f"✅ 买入成功: {buy_name}({buy_code})")
                    st.rerun()
                else:
                    st.error("❌ 买入失败 (检查风控限制)")
            else:
                st.warning("请填写完整信息")
    
    # --- 当前持仓 ---
    st.markdown("### 当前持仓")
    positions = tracker.positions
    
    if positions:
        for code, pos in positions.items():
            pnl_pct = (pos['current_price'] / pos['avg_cost'] - 1) * 100 if pos['avg_cost'] > 0 else 0
            pnl_val = (pos['current_price'] - pos['avg_cost']) * pos['shares']
            mv = pos['shares'] * pos['current_price']
            
            pnl_color = "🔴" if pnl_pct < 0 else "🟢"
            
            with st.container():
                cols = st.columns([2, 1, 1, 1, 1, 1])
                cols[0].markdown(f"**{pos['stock_name']}** ({code})")
                cols[1].metric("现价", f"{pos['current_price']:.2f}")
                cols[2].metric("盈亏", f"{pnl_pct:+.1f}%", f"{pnl_val:+,.0f}")
                cols[3].metric("市值", f"¥{mv:,.0f}")
                cols[4].markdown(f"叙事: {pos.get('narrative', '-')}")
                
                # 卖出按钮
                if cols[5].button(f"卖出", key=f"sell_{code}"):
                    sell_price = pos['current_price']
                    tracker.sell(code, sell_price, reason="手动卖出")
                    st.rerun()
                
                st.markdown(f"*成本:{pos['avg_cost']:.2f} | 股数:{pos['shares']} | "
                           f"建仓:{pos['entry_date']} | "
                           f"最高盈利:{pos.get('max_profit_pct', 0):.1f}%*")
                st.markdown("---")
    else:
        st.info("当前空仓")
    
    # --- 交易记录 ---
    st.markdown("### 交易记录")
    cache = get_data_cache()
    trades = cache.get_trades(tracker.account_id, days=30)
    
    if trades:
        trade_df = pd.DataFrame(trades)
        # 调整显示列
        display_cols = ['trade_date', 'action', 'stock_name', 'stock_code', 
                       'shares', 'price', 'amount', 'narrative', 'reason']
        available_cols = [c for c in display_cols if c in trade_df.columns]
        st.dataframe(trade_df[available_cols], use_container_width=True, hide_index=True)
    else:
        st.info("暂无交易记录")
    
    # --- 绩效历史 ---
    st.markdown("### 绩效历史")
    snapshots = cache.get_snapshots(tracker.account_id, days=60)
    
    if snapshots:
        snap_df = pd.DataFrame(snapshots)
        snap_df['snapshot_date'] = pd.to_datetime(snap_df['snapshot_date'])
        
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("**资产曲线**")
            chart_df = snap_df[['snapshot_date', 'total_value']].set_index('snapshot_date')
            st.line_chart(chart_df)
        
        with col2:
            st.markdown("**仓位比例变化**")
            chart_df2 = snap_df[['snapshot_date', 'position_ratio']].set_index('snapshot_date')
            st.area_chart(chart_df2)
    else:
        st.info("暂无历史快照，请先运行每日更新")


# ==================== 叙事分析页面 ====================

def render_narrative_analysis():
    """渲染叙事分析页面"""
    st.markdown("# 🔍 叙事分析")
    st.markdown("*叙事数据引擎 v3.0 — 60叙事类别 × 14平台热点 × NIS/EDI/NDW*")
    
    cache = get_data_cache()
    today = datetime.now().strftime('%Y%m%d')
    
    # ===== 快速热点概览 =====
    tab_engine, tab_hotspot, tab_coverage = st.tabs(["🎯 叙事引擎", "🔥 实时热点", "📋 叙事覆盖"])
    
    with tab_hotspot:
        st.markdown("### 🔥 多平台实时热点聚合")
        if st.button("📡 抓取最新热点", key="btn_hot"):
            with st.spinner("正在采集14个平台热点数据..."):
                try:
                    from hot_news_aggregator import HotNewsAggregator
                    agg = HotNewsAggregator()
                    items = agg.fetch_all(use_cache=False)
                    st.session_state['hot_items'] = items
                    st.success(f"采集到 {len(items)} 条热点新闻")
                except Exception as e:
                    st.error(f"热点采集失败: {e}")
        
        hot_items = st.session_state.get('hot_items', [])
        if hot_items:
            # 来源统计
            source_counts = {}
            for item in hot_items:
                source_counts[item.source] = source_counts.get(item.source, 0) + 1
            
            cols = st.columns(min(len(source_counts), 7))
            for i, (src, cnt) in enumerate(sorted(source_counts.items(), key=lambda x: -x[1])):
                if i < len(cols):
                    cols[i].metric(src, f"{cnt}条")
            
            # 叙事命中分析
            from narrative_data_engine import NARRATIVE_KNOWLEDGE
            narrative_hits = {}
            for item in hot_items:
                text = (item.title + ' ' + (item.content or '')).lower()
                for narr_name, narr_info in NARRATIVE_KNOWLEDGE.items():
                    for kw in narr_info.get('keywords', []):
                        if kw.lower() in text:
                            if narr_name not in narrative_hits:
                                narrative_hits[narr_name] = []
                            narrative_hits[narr_name].append(item.title[:60])
                            break
            
            if narrative_hits:
                st.markdown("#### 📊 热点中的叙事信号")
                sorted_hits = sorted(narrative_hits.items(), key=lambda x: -len(x[1]))
                for narr, titles in sorted_hits[:15]:
                    with st.expander(f"**{narr}** ({len(titles)}条命中)", expanded=len(titles) >= 5):
                        for t in titles[:5]:
                            st.markdown(f"- {t}")
            else:
                st.info("当前热点中未匹配到已知叙事关键词")
            
            # 全部热点列表
            with st.expander(f"📰 全部 {len(hot_items)} 条热点"):
                hot_df = pd.DataFrame([
                    {'来源': item.source, '标题': item.title[:80], '热度': item.hot or '-'}
                    for item in hot_items[:100]
                ])
                st.dataframe(hot_df, use_container_width=True, hide_index=True)
        else:
            st.info("点击上方按钮抓取热点数据")
    
    with tab_coverage:
        st.markdown("### 📋 叙事覆盖范围 (60个类别)")
        try:
            from narrative_data_engine import NARRATIVE_KNOWLEDGE
            # 按大类分组展示
            categories = {}
            for name, info in NARRATIVE_KNOWLEDGE.items():
                # 简单分组: 取叙事名的前缀
                prefix = name.split('-')[0] if '-' in name else name[:2]
                if prefix not in categories:
                    categories[prefix] = []
                categories[prefix].append({
                    'name': name,
                    'keywords': ', '.join(info.get('keywords', [])[:5]),
                    'keyword_count': len(info.get('keywords', [])),
                })
            
            st.metric("覆盖叙事", f"{len(NARRATIVE_KNOWLEDGE)} 个", f"{len(categories)} 个大类")
            
            for cat, items in sorted(categories.items()):
                with st.expander(f"**{cat}** ({len(items)}个子叙事)"):
                    for item in items:
                        st.markdown(f"- **{item['name']}**: {item['keywords']} ({item['keyword_count']}个关键词)")
        except Exception as e:
            st.error(f"加载叙事分类失败: {e}")
    
    with tab_engine:
        # ===== 叙事引擎 =====
        if st.button("🎯 运行叙事引擎", type="primary"):
            with st.spinner("正在采集14平台热点 + 计算 NIS/EDI/NDW (60个叙事)..."):
                try:
                    from narrative_data_engine import NarrativeDataEngine
                    engine = NarrativeDataEngine()
                    result = engine.run_full_analysis()
                    
                    # 保存到 session + 缓存
                    narr_rows = []
                    for narr, data in result.get('narratives', {}).items():
                        narr_rows.append({
                            'narrative': narr,
                            'nis': data['nis']['nis'],
                            'nv': data['nis']['nv'],
                            'np_days': data['nis']['np_days'],
                            'nei': data['nis']['nei'],
                            'edi': data['edi']['edi'],
                            'speed': data['edi']['speed'],
                            'scope': data['edi']['scope'],
                            'depth': data['edi']['depth'],
                            'ndw': data['ndw']['ndw'],
                            'ndw_level': data['ndw']['level'],
                            'signal_score': data['signal']['signal_score'],
                            'signal_level': data['signal']['signal_level'],
                            'action': data['signal']['action'],
                            'position_pct': data['signal']['position_pct'],
                            'limit_up_count': data['nis']['limit_up_count'],
                        })
                    
                    st.session_state['engine_result'] = {
                        'market_cycle': result.get('market_cycle', {}),
                        'narratives': narr_rows,
                    }
                    
                    if narr_rows:
                        cache.save_cached_data('ui_engine_result', today,
                                              pd.DataFrame(narr_rows), expire_hours=24)
                    
                    st.success(f"引擎分析完成! {len(narr_rows)} 个活跃叙事")
                except Exception as e:
                    st.error(f"引擎运行失败: {e}")
                    import traceback
                    st.code(traceback.format_exc())
        
        # 从缓存加载
        engine_data = st.session_state.get('engine_result')
        if not engine_data:
            cached = cache.get_cached_data('ui_engine_result', today)
            if cached is not None and not cached.empty:
                engine_data = {
                    'market_cycle': {},
                    'narratives': cached.to_dict('records')
                }
                st.session_state['engine_result'] = engine_data
        
        if engine_data:
            # 市场周期
            cycle = engine_data.get('market_cycle', {})
            if cycle:
                cycle_name = cycle.get('cycle', '?')
                cycle_icons = {'冰点期': '❄️', '启动期': '🌱', '发酵期': '🔥', 
                              '高潮期': '💥', '退潮期': '🌊', '混沌期': '❓'}
                icon = cycle_icons.get(cycle_name, '❓')
                
                st.markdown(f"### {icon} 市场周期: {cycle_name}")
                cols = st.columns(4)
                cols[0].metric("涨停家数", cycle.get('limit_up_count', '-'))
                cols[1].metric("炸板家数", cycle.get('fail_count', '-'))
                cols[2].metric("炸板率", f"{cycle.get('ban_rate', 0)*100:.0f}%")
                cols[3].metric("最高连板", cycle.get('max_consecutive', '-'))
            
            # 叙事指标表格
            narr_rows = engine_data.get('narratives', [])
            if narr_rows:
                st.markdown("### 📊 叙事核心指标")
                
                # 排序
                narr_rows_sorted = sorted(narr_rows, key=lambda x: x.get('signal_score', 0), reverse=True)
                
                # 展示表格
                display_rows = []
                for r in narr_rows_sorted:
                    display_rows.append({
                        '叙事': r['narrative'],
                        'NIS': f"{r['nis']:.3f}",
                        'EDI': f"{r['edi']:.3f}",
                        'NDW': f"{r['ndw']:.3f}",
                        'NDW等级': r.get('ndw_level', ''),
                        'Signal': f"{r['signal_score']:.4f}",
                        '信号': r.get('signal_level', ''),
                        '操作': r.get('action', ''),
                        '仓位%': r.get('position_pct', 0),
                        '涨停': r.get('limit_up_count', 0),
                    })
                
                df = pd.DataFrame(display_rows)
                st.dataframe(df, use_container_width=True, hide_index=True)
                
                # 每个叙事的详细指标
                st.markdown("### 📈 指标详情")
                for r in narr_rows_sorted:
                    score = r.get('signal_score', 0)
                    if score < 0.01:
                        continue
                    
                    with st.expander(f"📌 **{r['narrative']}** | Signal={score:.4f} | {r.get('action', '')}"):
                        c1, c2, c3 = st.columns(3)
                        
                        with c1:
                            st.markdown("**NIS 叙事强度**")
                            st.metric("NIS", f"{r['nis']:.3f}")
                            st.caption(f"传播速度 NV={r.get('nv', 0):.2f}")
                            st.caption(f"持续天数 NP={r.get('np_days', 0)}")
                            st.caption(f"情感强度 NEI={r.get('nei', 0):.2f}")
                        
                        with c2:
                            st.markdown("**EDI 情绪扩散**")
                            st.metric("EDI", f"{r['edi']:.3f}")
                            st.caption(f"扩散速度={r.get('speed', 0):.2f}")
                            st.caption(f"扩散范围={r.get('scope', 0):.2f}")
                            st.caption(f"扩散深度={r.get('depth', 0):.2f}")
                        
                        with c3:
                            st.markdown("**NDW 断裂预警**")
                            st.metric("NDW", f"{r['ndw']:.3f}")
                            st.markdown(f"等级: {r.get('ndw_level', '')}")
                            st.caption(f"涨停家数: {r.get('limit_up_count', 0)}")
            else:
                st.info("无活跃叙事")
        else:
            st.info("点击上方按钮运行叙事引擎")


# ==================== 引爆点监控页面 ====================

def render_ignition_monitor():
    """渲染引爆点监控页面 (v2.0: 14平台 + 60叙事 + 跨平台共振)"""
    st.markdown("# 🔥 叙事引爆点监控 v2.0")
    st.markdown("*14平台热点聚合 + 60叙事关键词 + 跨平台共振检测*")
    
    col1, col2, col3 = st.columns([1, 1, 2])
    with col1:
        use_llm = st.checkbox("启用LLM增强", value=False, key="ign_llm")
    with col2:
        st.caption("微博/知乎/头条/东财/新浪/澎湃/36氪等")
    
    if st.button("🔍 扫描引爆点 (多源)", type="primary"):
        with st.spinner("正在扫描14平台热点 + 60叙事关键词匹配..."):
            try:
                from ignition_monitor import IgnitionMonitor
                monitor = IgnitionMonitor(use_llm=use_llm)
                signals = monitor.run_scan()
                signal_data = [
                    {'narrative': s.narrative, 'trigger_type': s.trigger_type,
                     'trigger_detail': s.trigger_detail, 'severity': s.severity,
                     'score': s.score, 'related_stocks': s.related_stocks[:5],
                     'related_news': s.related_news[:3]}
                    for s in signals
                ]
                st.session_state['ignition_signals'] = signal_data
                st.session_state['ignition_kw_count'] = len(monitor.narrative_keywords)
                cache = get_data_cache()
                cache.save_cached_data('ui_ignition_signals',
                                      datetime.now().strftime('%Y%m%d'),
                                      pd.DataFrame(signal_data) if signal_data else pd.DataFrame(),
                                      expire_hours=24)
                if signals:
                    critical = sum(1 for s in signals if s.severity == 'critical')
                    warning = sum(1 for s in signals if s.severity == 'warning')
                    st.success(f"发现 {len(signals)} 个引爆点信号! (🔴严重{critical} 🟠警告{warning})")
                    try:
                        from notifier import Notifier
                        notifier = Notifier()
                        if notifier.has_any_channel:
                            notifier.send_ignition_alerts(signals)
                    except:
                        pass
                else:
                    st.info("未发现明显引爆点信号")
            except Exception as e:
                st.error(f"扫描失败: {e}")
    
    # 从缓存加载
    signal_data = st.session_state.get('ignition_signals')
    if not signal_data:
        cache = get_data_cache()
        cached = cache.get_cached_data('ui_ignition_signals', datetime.now().strftime('%Y%m%d'))
        if cached is not None and not cached.empty:
            signal_data = cached.to_dict('records')
            st.session_state['ignition_signals'] = signal_data
    
    if signal_data:
        # 分级Tab展示
        critical_s = [s for s in signal_data if s.get('severity') == 'critical']
        warning_s = [s for s in signal_data if s.get('severity') == 'warning']
        info_s = [s for s in signal_data if s.get('severity') == 'info']
        
        tab_c, tab_w, tab_i = st.tabs([
            f"🔴 严重 ({len(critical_s)})",
            f"🟠 警告 ({len(warning_s)})",
            f"🟢 信息 ({len(info_s)})"
        ])
        
        for tab, sigs in [(tab_c, critical_s), (tab_w, warning_s), (tab_i, info_s)]:
            with tab:
                if not sigs:
                    st.info("无此级别信号")
                    continue
                for s in sigs:
                    severity = s.get('severity', 'info')
                    icon = {'critical': '🔴', 'warning': '🟠', 'info': '🟢'}.get(severity, '❓')
                    narrative = s.get('narrative', '')
                    trigger_detail = s.get('trigger_detail', '')
                    score = s.get('score', 0)
                    related_stocks = s.get('related_stocks', [])
                    related_news = s.get('related_news', [])
                    
                    with st.container():
                        cols = st.columns([2, 3, 1])
                        cols[0].markdown(f"### {icon} {narrative}")
                        cols[1].markdown(f"**触发**: {trigger_detail}")
                        cols[2].metric("评分", f"{score:.0f}/100")
                        
                        detail_parts = []
                        if related_stocks:
                            stocks_str = ', '.join(related_stocks[:5]) if isinstance(related_stocks, list) else str(related_stocks)
                            detail_parts.append(f"📈 相关标的: {stocks_str}")
                        if related_news:
                            news_str = related_news[0] if isinstance(related_news, list) and related_news else str(related_news)
                            detail_parts.append(f"📰 关联新闻: {news_str}")
                        if detail_parts:
                            st.markdown("  \n".join(detail_parts))
                        st.markdown("---")


# ==================== 龙头识别页面 ====================

def render_leader_detection():
    """渲染龙头识别页面"""
    st.markdown("# 🏆 龙头识别")
    st.markdown("*首封时间 + 封成比 + 连板数 + 板块地位 + 市值适配 → 龙头评分*")
    
    if st.button("🔍 扫描今日龙头", type="primary"):
        with st.spinner("正在获取涨停数据并识别龙头..."):
            try:
                from leader_detector import LeaderDetector
                from realtime_analyzer import RealtimeAnalyzer
                import akshare as ak
                
                ld = LeaderDetector()
                
                # 获取涨停池
                limit_up_df = None
                try:
                    limit_up_df = ak.stock_zt_pool_em(date=datetime.now().strftime('%Y%m%d'))
                    st.info(f"获取到 {len(limit_up_df)} 只涨停股")
                except Exception as e:
                    st.warning(f"涨停池获取失败: {e}")
                
                # 尝试从实时分析获取叙事分组
                narratives_dict = {}
                try:
                    analyzer = RealtimeAnalyzer(use_llm=False)
                    analysis = analyzer.run_analysis()
                    for n_name, n_data in analysis.get('narratives', {}).items():
                        stocks = n_data.get('stocks', [])
                        if stocks:
                            narratives_dict[n_name] = stocks
                except:
                    pass
                
                # 如果没有叙事分组，从涨停池直接提取
                if not narratives_dict and limit_up_df is not None and not limit_up_df.empty:
                    all_stocks = []
                    for _, row in limit_up_df.iterrows():
                        code = str(row.get('代码', ''))
                        name = str(row.get('名称', ''))
                        continuous = 1
                        for col in ['连板数', '涨停统计']:
                            if col in row.index:
                                try:
                                    val = str(row[col])
                                    if '天' in val:
                                        continuous = int(val.split('天')[0])
                                    else:
                                        continuous = int(float(row[col]))
                                except:
                                    pass
                                break
                        all_stocks.append({'code': code, 'name': name, 'continuous': continuous})
                    narratives_dict['全部涨停'] = all_stocks
                
                # 识别龙头
                all_leaders = ld.detect_leaders_for_all_narratives(narratives_dict, limit_up_df)
                
                # 序列化结果
                leader_data = []
                for narr, leaders in all_leaders.items():
                    for l in leaders:
                        leader_data.append({
                            'narrative': narr, 'code': l.code, 'name': l.name,
                            'total_score': l.total_score, 'is_leader': l.is_leader,
                            'rank': l.rank, 'label': l.label,
                            'first_seal_time': l.first_seal_time,
                            'first_seal_score': l.first_seal_score,
                            'seal_ratio_score': l.seal_ratio_score,
                            'consecutive_score': l.consecutive_score,
                            'consecutive_days': l.consecutive_days,
                            'sector_rank_score': l.sector_rank_score,
                            'market_cap_score': l.market_cap_score,
                            'market_cap': l.market_cap,
                            'seal_ratio': l.seal_ratio,
                        })
                
                st.session_state['leader_data'] = leader_data
                # 持久化
                cache = get_data_cache()
                if leader_data:
                    cache.save_cached_data('ui_leader_data',
                                          datetime.now().strftime('%Y%m%d'),
                                          pd.DataFrame(leader_data),
                                          expire_hours=24)
                
                confirmed = [l for l in leader_data if l['is_leader']]
                st.success(f"扫描完成! 确认龙头 {len(confirmed)} 只 / 共 {len(leader_data)} 只涨停")
                
            except Exception as e:
                st.error(f"龙头识别失败: {e}")
                import traceback
                st.code(traceback.format_exc())
    
    # 从缓存加载
    leader_data = st.session_state.get('leader_data')
    if not leader_data:
        cache = get_data_cache()
        cached = cache.get_cached_data('ui_leader_data', datetime.now().strftime('%Y%m%d'))
        if cached is not None and not cached.empty:
            leader_data = cached.to_dict('records')
            st.session_state['leader_data'] = leader_data
    
    if leader_data:
        # 按叙事分组
        from collections import defaultdict
        by_narrative = defaultdict(list)
        for l in leader_data:
            by_narrative[l['narrative']].append(l)
        
        for narr_name, leaders in by_narrative.items():
            leaders.sort(key=lambda x: x['total_score'], reverse=True)
            confirmed = [l for l in leaders if l['is_leader']]
            
            with st.expander(f"📌 **{narr_name}** — {len(confirmed)} 只龙头 / {len(leaders)} 只涨停", expanded=True):
                rows = []
                for l in leaders:
                    rows.append({
                        '排名': l['label'] or f"#{l['rank']}",
                        '代码': l['code'],
                        '名称': l['name'],
                        '综合评分': f"{l['total_score']:.0f}",
                        '首封时间': l['first_seal_time'] or '-',
                        '首封分': f"{l['first_seal_score']:.0f}",
                        '封比分': f"{l['seal_ratio_score']:.0f}",
                        '连板': l['consecutive_days'],
                        '连板分': f"{l['consecutive_score']:.0f}",
                        '地位分': f"{l['sector_rank_score']:.0f}",
                        '市值(亿)': f"{l['market_cap']:.1f}" if l['market_cap'] > 0 else '-',
                    })
                
                df = pd.DataFrame(rows)
                st.dataframe(df, use_container_width=True, hide_index=True)
        
        # 评分说明
        with st.expander("📖 龙头评分规则", expanded=False):
            st.markdown("""
| 维度 | 权重 | 评分规则 |
|------|------|----------|
| 首封时间 | 30% | 09:35前=100, 09:45前=90, 10:00前=80, 10:30前=60 |
| 封成比 | 25% | >10%=100, 5-10%=80, 2-5%=60, 1-2%=40 |
| 连板数 | 25% | ≥5板=100, 4板=80, 3板=60, 2板=40, 首板=20 |
| 板块地位 | 10% | 龙一=100, 龙二=70, 龙三=50, 跟风=30 |
| 市值适配 | 10% | 50-200亿=100, 200-500亿=80, 30-50亿=70 |

**龙头确认**: 综合评分 ≥ 60
            """)
    else:
        st.info("点击上方按钮扫描今日龙头")


# ==================== 龙回头扫描页面 ====================

def render_second_wave():
    """渲染龙回头扫描页面"""
    st.markdown("# 🐉 龙回头/第二波扫描")
    st.markdown("*Gemini SIRS-V模型 + Kimi风控双视角*")
    
    max_stocks = st.slider("扫描标的数量", 5, 30, 10)
    
    if st.button("🔍 扫描龙回头机会", type="primary"):
        with st.spinner("正在扫描前龙头标的..."):
            try:
                from second_wave_scanner import SecondWaveScanner
                scanner = SecondWaveScanner()
                candidates = scanner.run_scan(max_stocks=max_stocks)
                st.session_state['second_wave_candidates'] = candidates
                
                if candidates:
                    st.success(f"发现 {len(candidates)} 个候选标的!")
                else:
                    st.info("暂无龙回头候选")
            except Exception as e:
                st.error(f"扫描失败: {e}")
    
    candidates = st.session_state.get('second_wave_candidates', [])
    if candidates:
        for c in candidates:
            rec_colors = {
                'Strong Buy': '🔴', 'Buy': '🟠', 'Watch': '🟡', 'Avoid': '⚪'
            }
            icon = rec_colors.get(c.final_recommendation, '❓')
            
            with st.expander(f"{icon} {c.name}({c.code}) | {c.final_recommendation} | "
                           f"综合评分: {c.total_score:.0f}"):
                col1, col2 = st.columns(2)
                
                with col1:
                    st.markdown("**Gemini 视角 (积极)**")
                    st.markdown(f"- 意见: {c.gemini_opinion}")
                    st.markdown(f"- 信心: {c.gemini_confidence*100:.0f}%")
                    st.markdown(f"- VCP评分: {c.vcp.score:.0f}")
                    st.markdown(f"- 地量评分: {c.ground_volume.score:.0f}")
                
                with col2:
                    st.markdown("**Kimi 视角 (保守)**")
                    st.markdown(f"- 意见: {c.kimi_opinion}")
                    st.markdown(f"- 信心: {c.kimi_confidence*100:.0f}%")
                    st.markdown(f"- 支撑评分: {c.support.score:.0f}")
                    st.markdown(f"- 重启评分: {c.restart.score:.0f}")
                
                st.markdown(f"*第一波涨幅: {c.first_wave_gain:.1f}% | "
                           f"最高连板: {c.max_consecutive} | "
                           f"叙事: {c.narrative}*")


# ==================== 社交媒体页面 ====================

def render_social_media():
    """渲染社交媒体数据页面"""
    st.markdown("# 🌐 社交媒体监控")
    st.markdown("*Telegram频道 + Twitter/X KOL + RSS财经源*")
    
    # 数据源状态
    try:
        from social_media_fetcher import SocialDataFetcher, load_config, save_config
        fetcher = SocialDataFetcher()
        status = fetcher.get_source_status()
        
        st.markdown("### 📋 数据源状态")
        cols = st.columns(4)
        
        # Telegram
        tg = status.get('telegram', {})
        tg_status = "🟢 已配置" if tg.get('configured') else ("🟡 未配置" if tg.get('installed') else "🔴 未安装")
        cols[0].metric("Telegram", f"{tg.get('channels', 0)} 频道", tg_status)
        
        # Twitter
        tw = status.get('twitter_rss', {})
        tw_status = "🟢 已启用" if tw.get('enabled') else "🔴 未启用"
        cols[1].metric("Twitter/X", f"{tw.get('accounts', 0)} 账号", tw_status)
        
        # RSS
        rss = status.get('rss', {})
        rss_status = "🟢 已启用" if rss.get('enabled') else "🔴 未启用"
        cols[2].metric("RSS订阅", f"{rss.get('feeds', 0)} 源", rss_status)
        
        # 国内
        dom = status.get('domestic', {})
        dom_status = "🟢 可用" if dom.get('installed') else "🔴 不可用"
        cols[3].metric("国内平台", "5个API", dom_status)
        
        st.markdown("---")
        
        # 拉取按钮
        col1, col2, col3 = st.columns([1, 1, 2])
        with col1:
            fetch_social = st.button("🔄 拉取社交媒体", type="primary")
        with col2:
            fetch_domestic = st.button("📊 拉取国内热度")
        
        # 拉取社交媒体
        if fetch_social:
            with st.spinner("正在拉取 Telegram + Twitter + RSS ..."):
                try:
                    messages = fetcher.fetch_all_messages(use_cache=False)
                    st.session_state['social_messages'] = [m.to_dict() for m in messages]
                    st.session_state['social_fetch_time'] = datetime.now().strftime('%H:%M:%S')
                    
                    if messages:
                        st.success(f"获取 {len(messages)} 条消息!")
                    else:
                        st.warning("未获取到消息，请检查数据源配置")
                except Exception as e:
                    st.error(f"获取失败: {e}")
        
        # 拉取国内热度
        if fetch_domestic:
            with st.spinner("正在获取国内平台热度数据..."):
                try:
                    hot_data = fetcher.get_domestic_hot_data()
                    st.session_state['domestic_hot'] = {
                        k: v.to_dict('records') if isinstance(v, pd.DataFrame) and not v.empty else []
                        for k, v in hot_data.items()
                    }
                    st.success("国内热度数据已更新!")
                except Exception as e:
                    st.error(f"获取失败: {e}")
        
        # 显示社交媒体消息
        social_msgs = st.session_state.get('social_messages', [])
        if social_msgs:
            fetch_time = st.session_state.get('social_fetch_time', '?')
            st.markdown(f"### 📰 社交媒体消息 ({len(social_msgs)} 条, 更新于 {fetch_time})")
            
            # 分源筛选
            sources = list(set(m.get('source', '?') for m in social_msgs))
            selected_sources = st.multiselect("筛选数据源", sources, default=sources)
            
            filtered = [m for m in social_msgs if m.get('source') in selected_sources]
            
            # 关键词搜索
            search_kw = st.text_input("🔍 关键词搜索", placeholder="输入关键词过滤...")
            if search_kw:
                search_kw_lower = search_kw.lower()
                filtered = [m for m in filtered 
                           if search_kw_lower in m.get('title', '').lower() 
                           or search_kw_lower in m.get('content', '').lower()]
            
            # 显示
            for i, msg in enumerate(filtered[:50]):
                src_icon = {'telegram': '📱', 'twitter': '🐦', 'rss': '📡'}.get(msg.get('source'), '❓')
                with st.container():
                    st.markdown(f"**{src_icon} [{msg.get('channel', '?')}]** {msg.get('title', '')}")
                    
                    detail_cols = st.columns([3, 1, 1])
                    with detail_cols[0]:
                        content = msg.get('content', '')
                        if len(content) > 200:
                            with st.expander("展开详情"):
                                st.text(content[:500])
                        elif content and content != msg.get('title', ''):
                            st.caption(content[:200])
                    
                    with detail_cols[1]:
                        ts = msg.get('timestamp', '')
                        if ts:
                            st.caption(f"⏰ {ts[:19]}")
                    
                    with detail_cols[2]:
                        url = msg.get('url', '')
                        if url:
                            st.markdown(f"[🔗 原文]({url})")
                    
                    tags = msg.get('tags', [])
                    if tags:
                        st.caption(f"🏷️ {', '.join(tags)}")
                    
                    if i < min(len(filtered) - 1, 49):
                        st.markdown("---")
        
        # 显示国内热度
        domestic_hot = st.session_state.get('domestic_hot', {})
        if domestic_hot:
            st.markdown("---")
            st.markdown("### 🇨🇳 国内平台热度")
            
            hot_names = {
                'xueqiu_deal': '雪球热门成交',
                'xueqiu_follow': '雪球热门关注',
                'xueqiu_tweet': '雪球热门讨论',
                'eastmoney_hot': '东财人气榜',
                'baidu_hot': '百度股市通热搜',
            }
            
            for key, display_name in hot_names.items():
                records = domestic_hot.get(key, [])
                if records:
                    with st.expander(f"📊 {display_name} ({len(records)} 条)", expanded=False):
                        df = pd.DataFrame(records)
                        st.dataframe(df.head(20), use_container_width=True, hide_index=True)
        
        # 配置管理
        st.markdown("---")
        with st.expander("⚙️ 社交媒体配置", expanded=False):
            cfg = load_config()
            
            st.markdown("#### Telegram 配置")
            st.markdown("获取 API 凭据: [my.telegram.org/apps](https://my.telegram.org/apps)")
            
            tg_enabled = st.checkbox("启用 Telegram", value=cfg['telegram'].get('enabled', False))
            tg_api_id = st.text_input("API ID", value=cfg['telegram'].get('api_id', ''), type="password")
            tg_api_hash = st.text_input("API Hash", value=cfg['telegram'].get('api_hash', ''), type="password")
            
            st.markdown("#### Telegram 频道")
            tg_channels_text = st.text_area(
                "频道列表 (每行一个: 用户名,显示名,语言)",
                value='\n'.join(
                    f"{ch['username']},{ch['name']},{ch.get('lang', 'zh')}"
                    for ch in cfg['telegram'].get('channels', [])
                ),
                height=120
            )
            
            st.markdown("#### Twitter/X 账号")
            tw_enabled = st.checkbox("启用 Twitter RSS", value=cfg['twitter_rss'].get('enabled', True))
            tw_accounts_text = st.text_area(
                "监控账号 (每行一个: handle,显示名,标签1|标签2)",
                value='\n'.join(
                    f"{a['handle']},{a['name']},{'|'.join(a.get('tags', []))}"
                    for a in cfg['twitter_rss'].get('accounts', [])
                ),
                height=120
            )
            
            st.markdown("#### RSS 源")
            rss_enabled = st.checkbox("启用 RSS", value=cfg['rss_feeds'].get('enabled', True))
            rss_feeds_text = st.text_area(
                "RSS 源 (每行一个: 名称,URL,语言,标签1|标签2)",
                value='\n'.join(
                    f"{f['name']},{f['url']},{f.get('lang', 'en')},{'|'.join(f.get('tags', []))}"
                    for f in cfg['rss_feeds'].get('feeds', [])
                ),
                height=120
            )
            
            if st.button("💾 保存配置", type="primary"):
                # 解析并保存
                cfg['telegram']['enabled'] = tg_enabled
                cfg['telegram']['api_id'] = tg_api_id
                cfg['telegram']['api_hash'] = tg_api_hash
                
                # 解析频道
                channels = []
                for line in tg_channels_text.strip().split('\n'):
                    parts = [p.strip() for p in line.split(',')]
                    if len(parts) >= 2:
                        channels.append({
                            'username': parts[0],
                            'name': parts[1],
                            'lang': parts[2] if len(parts) > 2 else 'zh'
                        })
                cfg['telegram']['channels'] = channels
                
                cfg['twitter_rss']['enabled'] = tw_enabled
                # 解析 Twitter 账号
                accounts = []
                for line in tw_accounts_text.strip().split('\n'):
                    parts = [p.strip() for p in line.split(',')]
                    if len(parts) >= 2:
                        accounts.append({
                            'handle': parts[0],
                            'name': parts[1],
                            'tags': parts[2].split('|') if len(parts) > 2 and parts[2] else []
                        })
                cfg['twitter_rss']['accounts'] = accounts
                
                cfg['rss_feeds']['enabled'] = rss_enabled
                # 解析 RSS 源
                feeds = []
                for line in rss_feeds_text.strip().split('\n'):
                    parts = [p.strip() for p in line.split(',')]
                    if len(parts) >= 2:
                        feeds.append({
                            'name': parts[0],
                            'url': parts[1],
                            'lang': parts[2] if len(parts) > 2 else 'en',
                            'tags': parts[3].split('|') if len(parts) > 3 and parts[3] else []
                        })
                cfg['rss_feeds']['feeds'] = feeds
                
                save_config(cfg)
                st.success("✅ 配置已保存! 下次拉取将使用新配置。")
                st.rerun()
    
    except ImportError as e:
        st.error(f"社交媒体模块加载失败: {e}")
        st.info("请确保 `social_media_fetcher.py` 存在且依赖已安装 (pip install telethon feedparser)")


# ==================== 全球简报页面 ====================

def render_global_briefing():
    """渲染全球简报页面"""
    st.markdown("# 🌏 盘前全球映射简报")
    st.markdown("*美股/港股/大宗商品 → A股映射*")
    
    use_llm = st.checkbox("启用LLM映射", value=False, key="gb_llm")
    
    if st.button("📡 生成全球简报", type="primary"):
        with st.spinner("正在获取全球市场数据..."):
            try:
                from global_briefing import GlobalBriefing
                gb = GlobalBriefing(use_llm=use_llm)
                briefing = gb.generate_briefing()
                st.session_state['global_briefing'] = briefing
                st.success("全球简报已生成!")
            except Exception as e:
                st.error(f"生成失败: {e}")
    
    briefing = st.session_state.get('global_briefing', {})
    if briefing:
        # 美股映射
        us_stocks = briefing.get('us_stocks', [])
        if us_stocks:
            st.markdown("### 🇺🇸 美股异动")
            for item in us_stocks:
                if isinstance(item, dict):
                    symbol = item.get('symbol', '?')
                    change = item.get('change_pct', 0)
                    icon = "📈" if change > 0 else "📉"
                    st.markdown(f"- {icon} **{item.get('name', symbol)}** ({symbol}): "
                               f"{change:+.1f}%")
                    a_sectors = item.get('a_sectors', [])
                    if a_sectors:
                        st.markdown(f"  → A股映射: {', '.join(a_sectors)}")
        
        # 商品映射
        commodities = briefing.get('commodities', [])
        if commodities:
            st.markdown("### 🏭 大宗商品")
            for item in commodities:
                if isinstance(item, dict):
                    name = item.get('name', '?')
                    change = item.get('change_pct', 0)
                    icon = "📈" if change > 0 else "📉"
                    st.markdown(f"- {icon} **{name}**: {change:+.1f}%")
        
        # 总结
        summary = briefing.get('summary', '')
        if summary:
            st.markdown("### 📝 分析总结")
            st.markdown(summary)
    else:
        # 加载最近的报告
        output_dir = os.path.join(SRC_DIR, 'output')
        briefing_files = sorted(
            [f for f in os.listdir(output_dir) if f.startswith('global_briefing_')]
            if os.path.exists(output_dir) else [],
            reverse=True
        )
        if briefing_files:
            filepath = os.path.join(output_dir, briefing_files[0])
            with open(filepath, 'r', encoding='utf-8') as f:
                saved_briefing = json.load(f)
            st.info(f"显示最近保存的简报: {briefing_files[0]}")
            st.json(saved_briefing)
        else:
            st.info("点击上方按钮生成全球简报")


# ==================== 系统设置页面 ====================

def render_settings():
    """渲染系统设置页面"""
    st.markdown("# ⚙️ 系统设置")
    
    tab1, tab2, tab3, tab4 = st.tabs(["📢 消息推送", "⏰ 定时任务", "💾 数据缓存", "🔧 模块状态"])
    
    # ==================== Tab1: 消息推送 ====================
    with tab1:
        st.markdown("### 📢 消息推送配置")
        st.markdown("分析完成后自动推送预警到 Telegram / 微信")
        
        try:
            from notifier import (load_notify_config, save_notify_config, 
                                  Notifier, TelegramBotNotifier)
            ncfg = load_notify_config()
            
            # --- Telegram Bot ---
            st.markdown("---")
            st.markdown("#### 🤖 Telegram Bot 推送")
            st.markdown("""
**配置步骤:**
1. 在 Telegram 搜索 **@BotFather**，发送 `/newbot`，按提示创建机器人
2. 创建完毕获得 **Bot Token** (形如 `123456:ABCdef...`)
3. 在 Telegram 搜索你刚创建的机器人，发一条消息（如"hello"）
4. 回到这里填入 Token，点「自动获取 Chat ID」
            """)
            
            tg_enabled = st.checkbox("启用 Telegram Bot 推送",
                                    value=ncfg['telegram_bot'].get('enabled', False))
            tg_token = st.text_input("Bot Token",
                                    value=ncfg['telegram_bot'].get('bot_token', ''),
                                    type="password", placeholder="123456:ABCdef...")
            
            col_a, col_b = st.columns(2)
            tg_chat_id = col_a.text_input("Chat ID",
                                          value=ncfg['telegram_bot'].get('chat_id', ''),
                                          placeholder="点右侧按钮自动获取")
            
            if col_b.button("🔍 自动获取 Chat ID"):
                if tg_token:
                    bot = TelegramBotNotifier(bot_token=tg_token, chat_id="")
                    test = bot.test_connection()
                    if test['ok']:
                        st.info(f"Bot 连接正常: @{test.get('bot_username', '?')}")
                        chat_id = bot.auto_detect_chat_id()
                        if chat_id:
                            tg_chat_id = chat_id
                            st.success(f"✅ 检测到 Chat ID: {chat_id}")
                            ncfg['telegram_bot']['chat_id'] = chat_id
                        else:
                            st.warning("未检测到消息，请先给 Bot 发一条消息，再重试")
                    else:
                        st.error(f"Bot Token 无效: {test.get('error', '')}")
                else:
                    st.warning("请先填入 Bot Token")
            
            # --- Server酱 微信推送 ---
            st.markdown("---")
            st.markdown("#### 💬 微信推送 - Server酱")
            st.markdown("注册地址: [sct.ftqq.com](https://sct.ftqq.com) (免费,微信扫码登录获取SendKey)")
            
            sc_enabled = st.checkbox("启用 Server酱",
                                    value=ncfg['wechat_serverchan'].get('enabled', False))
            sc_key = st.text_input("SendKey",
                                  value=ncfg['wechat_serverchan'].get('send_key', ''),
                                  type="password", placeholder="SCT...")
            
            # --- pushplus ---
            st.markdown("---")
            st.markdown("#### 💬 微信推送 - pushplus")
            st.markdown("注册地址: [pushplus.plus](https://www.pushplus.plus) (免费200条/天)")
            
            pp_enabled = st.checkbox("启用 pushplus",
                                    value=ncfg['wechat_pushplus'].get('enabled', False))
            pp_token = st.text_input("pushplus Token",
                                    value=ncfg['wechat_pushplus'].get('token', ''),
                                    type="password")
            
            # 保存按钮
            col1, col2 = st.columns(2)
            if col1.button("💾 保存推送配置", type="primary"):
                ncfg['telegram_bot']['enabled'] = tg_enabled
                ncfg['telegram_bot']['bot_token'] = tg_token
                ncfg['telegram_bot']['chat_id'] = tg_chat_id
                ncfg['wechat_serverchan']['enabled'] = sc_enabled
                ncfg['wechat_serverchan']['send_key'] = sc_key
                ncfg['wechat_pushplus']['enabled'] = pp_enabled
                ncfg['wechat_pushplus']['token'] = pp_token
                save_notify_config(ncfg)
                st.success("✅ 推送配置已保存!")
            
            if col2.button("🧪 发送测试消息"):
                # 临时应用配置
                ncfg['telegram_bot']['enabled'] = tg_enabled
                ncfg['telegram_bot']['bot_token'] = tg_token
                ncfg['telegram_bot']['chat_id'] = tg_chat_id
                ncfg['wechat_serverchan']['enabled'] = sc_enabled
                ncfg['wechat_serverchan']['send_key'] = sc_key
                ncfg['wechat_pushplus']['enabled'] = pp_enabled
                ncfg['wechat_pushplus']['token'] = pp_token
                save_notify_config(ncfg)
                
                notifier = Notifier()
                if notifier.has_any_channel:
                    results = notifier.send(
                        "🧪 叙事猎人测试",
                        "如果你收到这条消息，说明推送配置成功！\n"
                        f"测试时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                        level="info"
                    )
                    for ch, ok in results.items():
                        if ok:
                            st.success(f"✅ {ch} 推送成功!")
                        else:
                            st.error(f"❌ {ch} 推送失败")
                else:
                    st.warning("没有已启用的推送渠道，请先配置并保存")
        
        except Exception as e:
            st.error(f"推送模块加载失败: {e}")
    
    # ==================== Tab2: 定时任务 ====================
    with tab2:
        st.markdown("### ⏰ Windows 定时任务")
        st.markdown("设置后系统会在每个交易日自动运行分析并推送结果")
        
        try:
            from notifier import (load_notify_config, save_notify_config,
                                  create_windows_scheduled_tasks, remove_windows_scheduled_tasks)
            ncfg = load_notify_config()
            schedule = ncfg.get('schedule', {})
            
            col1, col2, col3 = st.columns(3)
            pre_time = col1.text_input("🌅 盘前时间", value=schedule.get('pre_market', '08:30'))
            market_time = col2.text_input("📈 盘中时间", value=schedule.get('market', '10:00'))
            post_time = col3.text_input("🌙 盘后时间", value=schedule.get('post_market', '15:30'))
            
            st.markdown(f"""
| 任务 | 时间 | 内容 |
|------|------|------|
| 🌅 盘前 | {pre_time} | 社交媒体扫描 → 全球简报 → 引爆点监控 → AH映射 |
| 📈 盘中 | {market_time} | 实时叙事分析 → 龙头识别 |
| 🌙 盘后 | {post_time} | 持仓更新风控 → 龙回头扫描 |
            """)
            
            col1, col2 = st.columns(2)
            
            if col1.button("✅ 创建定时任务", type="primary"):
                ncfg['schedule']['pre_market'] = pre_time
                ncfg['schedule']['market'] = market_time
                ncfg['schedule']['post_market'] = post_time
                ncfg['schedule']['enabled'] = True
                save_notify_config(ncfg)
                
                results = create_windows_scheduled_tasks()
                for r in results:
                    if r['success']:
                        st.success(f"✅ {r['task']} ({r['time']}) 创建成功")
                    else:
                        st.error(f"❌ {r['task']} 创建失败: {r.get('output', '')}")
            
            if col2.button("🗑️ 移除定时任务"):
                results = remove_windows_scheduled_tasks()
                for r in results:
                    if r['success']:
                        st.info(f"已移除: {r['task']}")
                    else:
                        st.warning(f"移除失败: {r['task']}")
        
        except Exception as e:
            st.error(f"定时任务模块加载失败: {e}")
    
    # ==================== Tab3: 数据缓存 ====================
    with tab3:
        st.markdown("### 💾 数据缓存")
        cache = get_data_cache()
        stats = cache.get_cache_stats()
        
        col1, col2, col3 = st.columns(3)
        for i, (table_name, count) in enumerate(stats.items()):
            if isinstance(count, int):
                [col1, col2, col3][i % 3].metric(table_name, count)
        
        st.markdown(f"最近更新: {stats.get('last_update', 'Never')}")
        
        if st.button("🧹 清理过期缓存"):
            deleted = cache.clear_expired()
            st.success(f"已清理 {deleted} 条过期缓存")
        
        st.markdown("---")
        st.markdown("### 👤 模拟账户")
        tracker = get_portfolio_tracker()
        st.markdown(f"- 账户ID: `{tracker.account_id}` | 账户名: {tracker.account_name}")
        st.markdown(f"- 初始资金: ¥{tracker.initial_capital:,.0f} | "
                    f"当前现金: ¥{tracker.cash:,.2f} | 总资产: ¥{tracker.total_value:,.2f}")
    
    # ==================== Tab4: 模块状态 ====================
    with tab4:
        st.markdown("### 🔧 模块状态")
        
        modules = [
            ("narrative_data_engine", "🎯 叙事数据引擎v2 (60叙事+5源NV)"),
            ("hot_news_aggregator", "📡 多平台热点聚合器 (14平台)"),
            ("portfolio_tracker", "💼 持仓跟踪器"),
            ("realtime_analyzer", "🔍 实时分析器v2 (60叙事)"),
            ("ignition_monitor", "🔥 引爆点监控v2 (跨平台共振)"),
            ("leader_detector", "🏆 龙头识别"),
            ("social_media_fetcher", "🌐 社交媒体"),
            ("background_monitor", "🔄 后台监听服务"),
            ("notifier", "📢 消息推送"),
            ("second_wave_scanner", "🐉 龙回头扫描"),
            ("global_briefing", "🌏 全球简报"),
            ("ah_stock_mapper", "🔀 AH股映射"),
            ("signal_calculator", "📊 信号计算器"),
            ("llm_interface", "🧠 LLM接口(本地+DeepSeek)"),
            ("narrative_knowledge_graph", "🗺️ 叙事知识图谱"),
        ]
        
        for mod_name, display_name in modules:
            try:
                __import__(mod_name)
                st.markdown(f"✅ {display_name}")
            except Exception as e:
                st.markdown(f"❌ {display_name}: {e}")


# ==================== 主路由 ====================

def main():
    page = render_sidebar()
    
    if page == "📊 仪表盘":
        render_dashboard()
    elif page == "💼 模拟持仓":
        render_portfolio()
    elif page == "🔍 叙事分析":
        render_narrative_analysis()
    elif page == "🔥 引爆点监控":
        render_ignition_monitor()
    elif page == "🏆 龙头识别":
        render_leader_detection()
    elif page == "🌐 社交媒体":
        render_social_media()
    elif page == "🐉 龙回头扫描":
        render_second_wave()
    elif page == "🌏 全球简报":
        render_global_briefing()
    elif page == "⚙️ 系统设置":
        render_settings()


if __name__ == "__main__":
    main()
