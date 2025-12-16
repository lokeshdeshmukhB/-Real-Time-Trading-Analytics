"""
Real-Time Trading Analytics Dashboard
Streamlit Frontend with Live Updates
"""

import streamlit as st
import requests
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import time
import json
from datetime import datetime

# Configuration
API_BASE = "http://localhost:8000"

# Page config
st.set_page_config(
    page_title="Trading Analytics Dashboard",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main {background-color: #0b0f14;}
    .stMetric {background-color: #1e293b; padding: 10px; border-radius: 8px;}
    div[data-testid="metric-container"] {background-color: #1e293b; padding: 15px; border-radius: 10px;}
</style>
""", unsafe_allow_html=True)

# Initialize session state
if 'symbols_started' not in st.session_state:
    st.session_state.symbols_started = False
if 'alert_rules' not in st.session_state:
    st.session_state.alert_rules = []
if 'last_update' not in st.session_state:
    st.session_state.last_update = time.time()

# Sidebar
with st.sidebar:
    st.title("📊 Trading Analytics")
    st.markdown("---")
    
    # System status
    try:
        response = requests.get(f"{API_BASE}/", timeout=2)
        if response.status_code == 200:
            data = response.json()
            st.success("✅ System Online")
            st.metric("Total Ticks", data.get('tick_count', 0))
        else:
            st.error("❌ System Offline")
    except:
        st.error("❌ Cannot connect to backend")
        st.info("Run: `python app.py`")
    
    st.markdown("---")
    
    # Symbol Configuration
    st.subheader("Symbol Selection")
    symbol_a = st.selectbox("Symbol A", ["btcusdt", "ethusdt", "bnbusdt"], key="symbol_a")
    symbol_b = st.selectbox("Symbol B", ["ethusdt", "btcusdt", "bnbusdt"], key="symbol_b", index=1)
    
    if symbol_a == symbol_b:
        st.warning("⚠️ Select different symbols")
    
    # Start/Stop Data Collection
    col1, col2 = st.columns(2)
    with col1:
        if st.button("🟢 Start", type="primary", use_container_width=True):
            try:
                symbols = list(set([symbol_a, symbol_b]))
                response = requests.post(
                    f"{API_BASE}/api/symbols/start",
                    json=symbols
                )
                if response.status_code == 200:
                    st.session_state.symbols_started = True
                    st.success("Started!")
                    time.sleep(0.5)
                    st.rerun()
            except Exception as e:
                st.error(f"Error: {e}")
    
    with col2:
        if st.button("🔴 Stop", use_container_width=True):
            try:
                symbols = list(set([symbol_a, symbol_b]))
                response = requests.post(
                    f"{API_BASE}/api/symbols/stop",
                    json=symbols
                )
                if response.status_code == 200:
                    st.session_state.symbols_started = False
                    st.info("Stopped")
            except Exception as e:
                st.error(f"Error: {e}")
    
    st.markdown("---")
    
    # Analytics Configuration
    st.subheader("⚙️ Settings")
    window_size = st.slider("Rolling Window", 10, 100, 20)
    timeframe = st.select_slider("Timeframe", ["1s", "1m", "5m"], value="1s")
    
    st.markdown("---")
    
    # Alert Configuration
    st.subheader("🚨 Alerts")
    
    with st.expander("Add Alert Rule"):
        alert_name = st.text_input("Alert Name", "High Z-Score")
        alert_metric = st.selectbox("Metric", ["z_score", "spread.current", "correlation", "momentum_divergence"])
        alert_operator = st.selectbox("Operator", [">", ">=", "<", "<="])
        alert_threshold = st.number_input("Threshold", value=2.0, step=0.1)
        
        if st.button("Add Alert"):
            try:
                rule = {
                    "name": alert_name,
                    "metric": alert_metric,
                    "operator": alert_operator,
                    "threshold": alert_threshold
                }
                response = requests.post(f"{API_BASE}/api/alerts/add", json=rule)
                if response.status_code == 200:
                    st.success("Alert added!")
            except Exception as e:
                st.error(f"Error: {e}")
    
    # Show active alerts
    try:
        response = requests.get(f"{API_BASE}/api/alerts")
        if response.status_code == 200:
            alert_data = response.json()
            if alert_data['rules']:
                st.write("**Active Rules:**")
                for rule_id, rule in alert_data['rules'].items():
                    st.caption(f"• {rule['name']}: {rule['metric']} {rule['operator']} {rule['threshold']}")
    except:
        pass

# Main content
st.title("📈 Real-Time Trading Analytics Dashboard")

if not st.session_state.symbols_started:
    st.info("👆 Click 'Start' in the sidebar to begin data collection")
    st.stop()

# Create tabs
tab1, tab2, tab3, tab4, tab5 = st.tabs(["📊 Live Analytics", "💹 Price Charts", "📈 Spread & Z-Score", "🔗 Correlation", "📋 Alerts"])

# Fetch analytics data
try:
    response = requests.get(
        f"{API_BASE}/api/analytics",
        params={
            "symbol_a": symbol_a,
            "symbol_b": symbol_b,
            "window": window_size,
            "timeframe": timeframe
        },
        timeout=5
    )
    
    if response.status_code == 200:
        analytics = response.json()
    else:
        analytics = {"status": "error"}
        
except Exception as e:
    st.error(f"Error fetching analytics: {e}")
    analytics = {"status": "error"}

# Tab 1: Live Analytics
with tab1:
    if analytics.get("status") == "success":
        st.markdown(f"**Last Update:** {analytics.get('timestamp', 'N/A')}")
        
        # Key Metrics
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric(
                f"{symbol_a.upper()} Price",
                f"${analytics['price_stats_a']['last']:.2f}",
                f"{analytics['price_stats_a']['returns']*100:.2f}%"
            )
        
        with col2:
            st.metric(
                f"{symbol_b.upper()} Price",
                f"${analytics['price_stats_b']['last']:.2f}",
                f"{analytics['price_stats_b']['returns']*100:.2f}%"
            )
        
        with col3:
            z_score = analytics['z_score']
            st.metric(
                "Z-Score",
                f"{z_score:.2f}",
                "🔴 High" if abs(z_score) > 2 else "🟢 Normal"
            )
        
        with col4:
            st.metric(
                "Correlation",
                f"{analytics['correlation']:.3f}",
                "Strong" if abs(analytics['correlation']) > 0.7 else "Weak"
            )
        
        st.markdown("---")
        
        # Detailed Statistics
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader(f"📊 {symbol_a.upper()} Statistics")
            stats_a = analytics['price_stats_a']
            df_stats_a = pd.DataFrame([{
                "Mean": f"${stats_a['mean']:.2f}",
                "Std Dev": f"${stats_a['std']:.2f}",
                "VWAP": f"${stats_a['vwap']:.2f}",
                "Min": f"${stats_a['min']:.2f}",
                "Max": f"${stats_a['max']:.2f}"
            }]).T
            df_stats_a.columns = ['Value']
            st.dataframe(df_stats_a, use_container_width=True)
        
        with col2:
            st.subheader(f"📊 {symbol_b.upper()} Statistics")
            stats_b = analytics['price_stats_b']
            df_stats_b = pd.DataFrame([{
                "Mean": f"${stats_b['mean']:.2f}",
                "Std Dev": f"${stats_b['std']:.2f}",
                "VWAP": f"${stats_b['vwap']:.2f}",
                "Min": f"${stats_b['min']:.2f}",
                "Max": f"${stats_b['max']:.2f}"
            }]).T
            df_stats_b.columns = ['Value']
            st.dataframe(df_stats_b, use_container_width=True)
        
        st.markdown("---")
        
        # Regression & Spread Metrics
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric("Hedge Ratio", f"{analytics['hedge_ratio']:.4f}")
            st.metric("R²", f"{analytics['r_squared']:.4f}")
        
        with col2:
            st.metric("Spread (Current)", f"{analytics['spread']['current']:.4f}")
            st.metric("Spread Mean", f"{analytics['spread']['mean']:.4f}")
        
        with col3:
            st.metric("Spread Std", f"{analytics['spread']['std']:.4f}")
            st.metric("Momentum Divergence", f"{analytics['momentum_divergence']:.4f}")
        
        st.markdown("---")
        
        # ADF Test
        col1, col2 = st.columns([3, 1])
        with col1:
            st.subheader("📉 Stationarity Test (ADF)")
        with col2:
            if st.button("Run ADF Test", type="primary"):
                try:
                    response = requests.post(
                        f"{API_BASE}/api/analytics/adf",
                        params={
                            "symbol_a": symbol_a,
                            "symbol_b": symbol_b,
                            "window": window_size * 2
                        }
                    )
                    if response.status_code == 200:
                        adf_result = response.json()
                        if adf_result.get("status") == "success":
                            col_a, col_b, col_c = st.columns(3)
                            with col_a:
                                st.metric("ADF Statistic", f"{adf_result['adf_statistic']:.4f}")
                            with col_b:
                                st.metric("P-Value", f"{adf_result['p_value']:.4f}")
                            with col_c:
                                if adf_result['is_stationary']:
                                    st.success("✅ Stationary")
                                else:
                                    st.warning("⚠️ Not Stationary")
                            
                            st.write("**Critical Values:**")
                            st.json(adf_result['critical_values'])
                        else:
                            st.error("Insufficient data for ADF test")
                except Exception as e:
                    st.error(f"Error: {e}")
    
    elif analytics.get("status") == "insufficient_data":
        st.warning(f"⏳ Collecting data... Need {analytics['required']} bars, have {analytics.get('available_a', 0)} for {symbol_a} and {analytics.get('available_b', 0)} for {symbol_b}")
        st.info(f"Data is being collected in the background. This page will auto-refresh.")
    
    else:
        st.error("Unable to compute analytics. Please ensure symbols are started.")

# Tab 2: Price Charts
with tab2:
    if analytics.get("status") == "success":
        # Create subplots
        fig = make_subplots(
            rows=2, cols=1,
            subplot_titles=(f"{symbol_a.upper()} & {symbol_b.upper()} Prices", "Volume"),
            vertical_spacing=0.15,
            row_heights=[0.7, 0.3]
        )
        
        timestamps = pd.to_datetime(analytics['timestamps'])
        
        # Price chart
        fig.add_trace(
            go.Scatter(
                x=timestamps,
                y=analytics['prices_a'],
                name=symbol_a.upper(),
                line=dict(color='#3b82f6', width=2),
                hovertemplate='%{y:.2f}<extra></extra>'
            ),
            row=1, col=1
        )
        
        fig.add_trace(
            go.Scatter(
                x=timestamps,
                y=analytics['prices_b'],
                name=symbol_b.upper(),
                line=dict(color='#10b981', width=2),
                yaxis='y2',
                hovertemplate='%{y:.2f}<extra></extra>'
            ),
            row=1, col=1
        )
        
        fig.update_xaxes(title_text="Time", row=2, col=1)
        fig.update_yaxes(title_text=f"{symbol_a.upper()} Price", row=1, col=1)
        fig.update_yaxes(title_text="Volume", row=2, col=1)
        
        fig.update_layout(
            height=700,
            hovermode='x unified',
            template='plotly_dark',
            showlegend=True,
            legend=dict(x=0, y=1.1, orientation='h')
        )
        
        st.plotly_chart(fig, use_container_width=True)
        
        # Export button
        if st.button("📥 Export Price Data"):
            try:
                response = requests.get(
                    f"{API_BASE}/api/export/analytics",
                    params={
                        "symbol_a": symbol_a,
                        "symbol_b": symbol_b,
                        "timeframe": timeframe
                    }
                )
                if response.status_code == 200:
                    st.download_button(
                        "Download CSV",
                        response.text,
                        f"analytics_{symbol_a}_{symbol_b}.csv",
                        "text/csv"
                    )
            except Exception as e:
                st.error(f"Error: {e}")
    
    else:
        st.info("Waiting for data...")

# Tab 3: Spread & Z-Score
with tab3:
    if analytics.get("status") == "success":
        timestamps = pd.to_datetime(analytics['timestamps'])
        spread = analytics['spread_series']
        
        # Spread chart
        fig_spread = go.Figure()
        
        fig_spread.add_trace(go.Scatter(
            x=timestamps,
            y=spread,
            name="Spread",
            line=dict(color='#f59e0b', width=2),
            fill='tozeroy',
            fillcolor='rgba(245, 158, 11, 0.1)'
        ))
        
        # Add mean line
        fig_spread.add_hline(
            y=analytics['spread']['mean'],
            line_dash="dash",
            line_color="gray",
            annotation_text="Mean"
        )
        
        # Add +/- 2 std lines
        mean = analytics['spread']['mean']
        std = analytics['spread']['std']
        fig_spread.add_hline(y=mean + 2*std, line_dash="dot", line_color="red", annotation_text="+2σ")
        fig_spread.add_hline(y=mean - 2*std, line_dash="dot", line_color="red", annotation_text="-2σ")
        
        fig_spread.update_layout(
            title="Spread Over Time",
            xaxis_title="Time",
            yaxis_title="Spread",
            height=400,
            template='plotly_dark'
        )
        
        st.plotly_chart(fig_spread, use_container_width=True)
        
        # Z-Score gauge
        z_score = analytics['z_score']
        
        fig_gauge = go.Figure(go.Indicator(
            mode="gauge+number+delta",
            value=z_score,
            domain={'x': [0, 1], 'y': [0, 1]},
            title={'text': "Z-Score"},
            delta={'reference': 0},
            gauge={
                'axis': {'range': [-3, 3]},
                'bar': {'color': "darkblue"},
                'steps': [
                    {'range': [-3, -2], 'color': "lightcoral"},
                    {'range': [-2, 2], 'color': "lightgray"},
                    {'range': [2, 3], 'color': "lightcoral"}
                ],
                'threshold': {
                    'line': {'color': "red", 'width': 4},
                    'thickness': 0.75,
                    'value': 2
                }
            }
        ))
        
        fig_gauge.update_layout(height=300, template='plotly_dark')
        st.plotly_chart(fig_gauge, use_container_width=True)
    
    else:
        st.info("Waiting for data...")

# Tab 4: Correlation
with tab4:
    if analytics.get("status") == "success":
        st.metric("Current Correlation", f"{analytics['correlation']:.4f}")
        
        # Scatter plot
        fig_scatter = go.Figure()
        
        fig_scatter.add_trace(go.Scatter(
            x=analytics['prices_b'],
            y=analytics['prices_a'],
            mode='markers',
            marker=dict(
                size=8,
                color=analytics['prices_a'],
                colorscale='Viridis',
                showscale=True,
                colorbar=dict(title=symbol_a.upper())
            ),
            text=[f"Time: {t}" for t in analytics['timestamps']],
            hovertemplate='%{x:.2f}, %{y:.2f}<extra></extra>'
        ))
        
        # Add regression line
        prices_a = analytics['prices_a']
        prices_b = analytics['prices_b']
        hedge_ratio = analytics['hedge_ratio']
        
        x_line = [min(prices_b), max(prices_b)]
        y_line = [hedge_ratio * x for x in x_line]
        
        fig_scatter.add_trace(go.Scatter(
            x=x_line,
            y=y_line,
            mode='lines',
            name=f'Regression (β={hedge_ratio:.4f})',
            line=dict(color='red', dash='dash')
        ))
        
        fig_scatter.update_layout(
            title=f"{symbol_a.upper()} vs {symbol_b.upper()}",
            xaxis_title=f"{symbol_b.upper()} Price",
            yaxis_title=f"{symbol_a.upper()} Price",
            height=500,
            template='plotly_dark'
        )
        
        st.plotly_chart(fig_scatter, use_container_width=True)
    
    else:
        st.info("Waiting for data...")

# Tab 5: Alerts
with tab5:
    st.subheader("🚨 Alert History")
    
    try:
        response = requests.get(f"{API_BASE}/api/alerts")
        if response.status_code == 200:
            alert_data = response.json()
            
            # Show rules
            if alert_data['rules']:
                st.write("**Active Alert Rules:**")
                for rule_id, rule in alert_data['rules'].items():
                    col1, col2 = st.columns([4, 1])
                    with col1:
                        st.info(f"**{rule['name']}**: {rule['metric']} {rule['operator']} {rule['threshold']}")
                    with col2:
                        if st.button("Delete", key=f"del_{rule_id}"):
                            requests.delete(f"{API_BASE}/api/alerts/{rule_id}")
                            st.rerun()
            else:
                st.info("No active alert rules. Add one in the sidebar!")
            
            st.markdown("---")
            
            # Show recent triggers
            if alert_data['recent_triggers']:
                st.write("**Recent Triggers:**")
                df_triggers = pd.DataFrame(alert_data['recent_triggers'])
                df_triggers = df_triggers[['timestamp', 'rule_name', 'metric', 'value', 'threshold']]
                st.dataframe(df_triggers, use_container_width=True)
            else:
                st.info("No alerts triggered yet")
    
    except Exception as e:
        st.error(f"Error loading alerts: {e}")

# Auto-refresh
if st.session_state.symbols_started:
    if time.time() - st.session_state.last_update > 2:  # Refresh every 2 seconds
        st.session_state.last_update = time.time()
        time.sleep(2)
        st.rerun()