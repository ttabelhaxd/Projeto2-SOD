"""E-Procurement Analytics Dashboard

Simple dashboard to visualize tender data from Gold layer.

Usage:
    streamlit run dashboard/app.py
"""

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


# Page config
st.set_page_config(
    page_title="E-Procurement Analytics",
    page_icon="📊",
    layout="wide",
)

# Cache data loading
@st.cache_data
def load_data():
    """Load Gold layer data."""
    opportunities_path = project_root / "data/gold/opportunity_catalog/opportunities.parquet"
    metrics_path = project_root / "data/gold/metrics/summary_stats.parquet"

    if not opportunities_path.exists():
        st.error(f"Data not found: {opportunities_path}")
        st.stop()

    df = pd.read_parquet(opportunities_path)

    # Convert price to float
    df['contract_price'] = df['contract_price'].apply(
        lambda x: float(x) if pd.notna(x) else None
    )

    # Parse dates
    df['publication_date'] = pd.to_datetime(df['publication_date'])
    df['month'] = df['publication_date'].dt.to_period('M').astype(str)

    return df


def main():
    """Main dashboard."""
    st.title("E-Procurement Analytics Dashboard")
    st.markdown("---")

    # Load data
    df = load_data()

    # Sidebar filters
    st.sidebar.header("Filters")

    # Procedure type filter
    procedure_types = ["All"] + sorted(df['procedure_type'].dropna().unique().tolist())
    selected_procedure = st.sidebar.selectbox("Procedure Type", procedure_types)

    # Price range filter
    min_price = st.sidebar.number_input(
        "Min Price (EUR)",
        min_value=0,
        value=0,
        step=10000
    )

    # Apply filters
    filtered_df = df.copy()
    if selected_procedure != "All":
        filtered_df = filtered_df[filtered_df['procedure_type'] == selected_procedure]
    if min_price > 0:
        filtered_df = filtered_df[filtered_df['contract_price'] >= min_price]

    # Key Metrics Row
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("Total Tenders", f"{len(filtered_df):,}")

    with col2:
        total_value = filtered_df['contract_price'].sum()
        st.metric("Total Value", f"€{total_value:,.0f}")

    with col3:
        avg_value = filtered_df['contract_price'].mean()
        st.metric("Average Value", f"€{avg_value:,.0f}")

    with col4:
        max_value = filtered_df['contract_price'].max()
        st.metric("Max Value", f"€{max_value:,.0f}")

    st.markdown("---")

    # Charts Row 1
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Tenders by Procedure Type")
        proc_counts = filtered_df['procedure_type'].value_counts().head(10)
        fig = px.bar(
            x=proc_counts.values,
            y=proc_counts.index,
            orientation='h',
            labels={'x': 'Number of Tenders', 'y': 'Procedure Type'},
        )
        fig.update_layout(showlegend=False, height=400)
        st.plotly_chart(fig, width='stretch')

    with col2:
        st.subheader("Total Value by Procedure Type")
        proc_values = filtered_df.groupby('procedure_type')['contract_price'].sum().sort_values(ascending=False).head(10)
        fig = px.bar(
            x=proc_values.values,
            y=proc_values.index,
            orientation='h',
            labels={'x': 'Total Value (EUR)', 'y': 'Procedure Type'},
        )
        fig.update_layout(showlegend=False, height=400)
        st.plotly_chart(fig, width='stretch')

    st.markdown("---")

    # Charts Row 2
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Top 10 Contracting Authorities")
        auth_counts = filtered_df['contracting_authority'].value_counts().head(10)
        fig = px.bar(
            x=auth_counts.values,
            y=auth_counts.index,
            orientation='h',
            labels={'x': 'Number of Tenders', 'y': 'Authority'},
        )
        fig.update_layout(showlegend=False, height=400)
        st.plotly_chart(fig, width='stretch')

    with col2:
        st.subheader("Top 10 Authorities by Value")
        auth_values = filtered_df.groupby('contracting_authority')['contract_price'].sum().sort_values(ascending=False).head(10)
        fig = px.bar(
            x=auth_values.values,
            y=auth_values.index,
            orientation='h',
            labels={'x': 'Total Value (EUR)', 'y': 'Authority'},
        )
        fig.update_layout(showlegend=False, height=400)
        st.plotly_chart(fig, width='stretch')

    st.markdown("---")

    # Charts Row 3
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Tenders by Month")
        monthly = filtered_df.groupby('month').size().reset_index(name='count')
        fig = px.line(
            monthly,
            x='month',
            y='count',
            labels={'month': 'Month', 'count': 'Number of Tenders'},
            markers=True
        )
        fig.update_layout(showlegend=False, height=400)
        st.plotly_chart(fig, width='stretch')

    with col2:
        st.subheader("Price Distribution")
        fig = px.histogram(
            filtered_df[filtered_df['contract_price'] > 0],
            x='contract_price',
            nbins=50,
            labels={'contract_price': 'Contract Price (EUR)'},
        )
        fig.update_layout(showlegend=False, height=400)
        st.plotly_chart(fig, width='stretch')

    st.markdown("---")

    # Top CPV Codes
    st.subheader("Top 10 CPV Codes")
    cpv_counts = filtered_df['cpv_code'].value_counts().head(10)
    cpv_df = pd.DataFrame({
        'CPV Code': cpv_counts.index,
        'Count': cpv_counts.values
    })
    # Add description
    cpv_df['Description'] = cpv_df['CPV Code'].apply(
        lambda x: filtered_df[filtered_df['cpv_code'] == x]['cpv_description'].iloc[0]
        if len(filtered_df[filtered_df['cpv_code'] == x]) > 0 else ''
    )
    st.dataframe(cpv_df, width='stretch', hide_index=True)

    st.markdown("---")

    # Recent Tenders Table
    st.subheader("Recent High-Value Tenders")
    recent = filtered_df.nlargest(20, 'contract_price')[
        ['contract_object', 'contracting_authority', 'contract_price', 'publication_date', 'procedure_type']
    ].copy()
    recent['contract_price'] = recent['contract_price'].apply(lambda x: f"€{x:,.2f}")
    recent['publication_date'] = recent['publication_date'].dt.strftime('%Y-%m-%d')
    recent.columns = ['Contract', 'Authority', 'Price', 'Date', 'Procedure']
    st.dataframe(recent, width='stretch', hide_index=True)

    # Footer
    st.markdown("---")
    st.caption(f"Data: {len(df):,} tenders | Last updated: {df['publication_date'].max().strftime('%Y-%m-%d')}")


if __name__ == "__main__":
    main()
