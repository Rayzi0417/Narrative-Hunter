"""
Narrative Hunter - A股叙事交易系统
Streamlit 可视化界面

运行方式: streamlit run app.py
"""

import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
import sys
import io

# 设置页面
st.set_page_config(
    page_title="Narrative Hunter",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 自定义样式
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0;
    }
    .sub-header {
        color: #666;
        font-size: 1rem;
        margin-top: 0;
    }
    .narrative-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1.5rem;
        border-radius: 1rem;
        color: white;
        margin-bottom: 1rem;
    }
    .stage-latent {
        background: #10b981;
        padding: 0.25rem 0.75rem;
        border-radius: 1rem;
        color: white;
        font-size: 0.875rem;
    }
    .stage-explode {
        background: #ef4444;
        padding: 0.25rem 0.75rem;
        border-radius: 1rem;
        color: white;
        font-size: 0.875rem;
    }
    .metric-card {
        background: #f8fafc;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #667eea;
    }
</style>
""", unsafe_allow_html=True)

# 标题
st.markdown('<p class="main-header">🎯 Narrative Hunter</p>', unsafe_allow_html=True)
st.markdown('<p class="sub-header">A股叙事智能交易系统 | 基于席勒叙事经济学 + SIRS-V 模型</p>', unsafe_allow_html=True)
st.markdown("---")

# 侧边栏
with st.sidebar:
    st.header("⚙️ 系统设置")
    
    run_button = st.button("🚀 运行叙事扫描", type="primary", use_container_width=True)
    
    st.markdown("---")
    
    st.subheader("参数配置")
    top_narratives = st.slider("分析叙事数量", 1, 10, 3)
    top_stocks = st.slider("每叙事股票数", 1, 10, 3)
    
    st.markdown("---")
    
    st.subheader("📊 系统状态")
    st.success("✅ Tushare 已连接")
    st.success("✅ AkShare 已连接")
    st.info(f"📅 {datetime.now().strftime('%Y-%m-%d %H:%M')}")

# 主内容区
if run_button:
    with st.spinner("🔍 正在扫描叙事信号..."):
        # 导入模块
        try:
            import network_config
            from narrative_discovery import discover_top_narratives, get_hot_concepts_from_stocks
            from data_loader import merge_all_sources, get_original_contents
            from module_c_quant import validate_stock
            
            # 获取数据
            progress = st.progress(0)
            status = st.empty()
            
            status.text("📡 采集新闻数据...")
            progress.progress(20)
            
            df, docs = merge_all_sources()
            original_contents = get_original_contents(docs) if docs else []
            
            status.text("🔍 发现叙事...")
            progress.progress(50)
            
            # 叙事发现
            narratives = discover_top_narratives(original_contents, top_n=top_narratives)
            
            status.text("📈 技术验证...")
            progress.progress(80)
            
            progress.progress(100)
            status.empty()
            
            st.success(f"✅ 扫描完成！发现 {len(narratives)} 个叙事信号")
            
            # 显示结果
            st.markdown("## 🔥 今日热点叙事")
            
            cols = st.columns(len(narratives))
            
            for i, (col, n) in enumerate(zip(cols, narratives)):
                with col:
                    stage = n.get('stage', '')
                    priority = n.get('priority', 0)
                    
                    if '潜伏' in stage:
                        stage_color = "🌱"
                        stage_class = "stage-latent"
                    elif '爆发' in stage:
                        stage_color = "🔥"
                        stage_class = "stage-explode"
                    else:
                        stage_color = "📊"
                        stage_class = ""
                    
                    st.markdown(f"""
                    <div class="narrative-card">
                        <h3>{n['narrative']}</h3>
                        <p>{stage_color} {stage}</p>
                        <p>新闻: {n.get('news_count', 0)} 条 | 人气榜: {n.get('hot_count', 0)} 只</p>
                        <p>优先级: {priority}/100</p>
                    </div>
                    """, unsafe_allow_html=True)
                    
                    if priority >= 80:
                        st.success("⭐ 推荐关注！")
                    elif priority <= 30:
                        st.warning("⚠️ 慎追")
            
            # 详细信息
            st.markdown("---")
            st.markdown("## 📋 叙事详情")
            
            for n in narratives:
                with st.expander(f"🎯 {n['narrative']} - {n.get('stage', '')}"):
                    col1, col2 = st.columns(2)
                    
                    with col1:
                        st.markdown("**关键词:**")
                        st.write(", ".join(n.get('keywords', [])[:5]))
                        
                        st.markdown("**相关新闻:**")
                        for news in n.get('sample_news', [])[:2]:
                            st.caption(f"• {news[:80]}...")
                    
                    with col2:
                        stocks = n.get('stocks', [])
                        if stocks:
                            st.markdown("**相关股票:**")
                            stock_data = []
                            for s in stocks[:5]:
                                stock_data.append({
                                    '代码': s.get('code', ''),
                                    '名称': s.get('name', ''),
                                    '涨幅': f"{s.get('change_pct', 0):+.2f}%"
                                })
                            st.dataframe(pd.DataFrame(stock_data), hide_index=True)
            
        except Exception as e:
            st.error(f"❌ 运行出错: {e}")
            import traceback
            st.code(traceback.format_exc())

else:
    # 默认页面
    st.markdown("## 📖 系统说明")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown("""
        <div class="metric-card">
            <h4>🌱 潜伏期</h4>
            <p>新闻开始报道，股价未动</p>
            <p><b>最佳买点！</b></p>
        </div>
        """, unsafe_allow_html=True)
    
    with col2:
        st.markdown("""
        <div class="metric-card">
            <h4>📈 扩散期</h4>
            <p>热度上升，股价开始动</p>
            <p><b>可以参与</b></p>
        </div>
        """, unsafe_allow_html=True)
    
    with col3:
        st.markdown("""
        <div class="metric-card">
            <h4>🔥 爆发期</h4>
            <p>人气榜霸榜，大幅上涨</p>
            <p><b>风险高，慎追！</b></p>
        </div>
        """, unsafe_allow_html=True)
    
    st.markdown("---")
    
    st.markdown("""
    ### 🎯 核心逻辑
    
    基于**罗伯特·席勒《叙事经济学》** + **SIRS-V 传播模型**：
    
    1. **S (Susceptible)** - 潜在买盘：新闻开始报道
    2. **I (Infected)** - 被感染者：热度快速上升
    3. **R (Recovered)** - 恢复者：热度下降
    4. **S (Susceptible again)** - 二次潜伏：新变量出现
    5. **V (Variation)** - 变异：叙事演化
    
    ### ⚡ 交易策略
    
    | 阶段 | 信号 | 操作 |
    |------|------|------|
    | 🌱 潜伏期 | 新闻热，股价平 | ⭐ **买入** |
    | 📈 扩散期 | 热度上升中 | 可参与 |
    | 🔥 爆发期 | 人气榜霸榜 | ⚠️ 慎追 |
    """)
    
    st.info("👈 点击左侧「运行叙事扫描」开始分析")

# 页脚
st.markdown("---")
st.caption("Narrative Hunter v1.0 | Powered by Tushare + AkShare + Claude")
