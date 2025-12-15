"""E-Procurement Analytics Dashboard

Multi-page dashboard to visualize tender data and company recommendations.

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
    page_icon="",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Cache data loading
@st.cache_data
def load_opportunities():
    """Load Gold layer opportunities data."""
    opportunities_path = project_root / "data/gold/opportunity_catalog/opportunities.parquet"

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


@st.cache_data
def load_recommendations():
    """Load company recommendations data."""
    recs_path = project_root / "data/gold/company_recommendations/recommendations.parquet"

    if not recs_path.exists():
        return None

    df = pd.read_parquet(recs_path)

    # Convert price to float
    if 'contract_price' in df.columns:
        df['contract_price'] = df['contract_price'].apply(
            lambda x: float(x) if pd.notna(x) else None
        )

    # Parse dates
    if 'publication_date' in df.columns:
        df['publication_date'] = pd.to_datetime(df['publication_date'])

    return df


@st.cache_data
def load_companies():
    """Load companies data."""
    companies_path = project_root / "data/companies/companies.csv"

    if not companies_path.exists():
        return None

    return pd.read_csv(companies_path)


def show_tenders_of_interest():
    """Show Tenders of Interest page."""
    st.title("Tenders of Interest")
    st.markdown("Personalized tender recommendations for your companies")
    st.markdown("---")

    # Load data
    recs_df = load_recommendations()
    companies_df = load_companies()

    if recs_df is None or len(recs_df) == 0:
        st.warning("No recommendations found. Run the matching pipeline first:")
        st.code("uv run python pipelines/recommendation/company_matcher.py")
        return

    if companies_df is None:
        st.error("No companies data found")
        return

    # Sidebar - Company selection
    st.sidebar.header("Select Company")

    company_options = ["All Companies"] + companies_df['company_name'].tolist()
    selected_company_name = st.sidebar.selectbox("Company", company_options)

    # Sidebar - Filters
    st.sidebar.markdown("---")
    st.sidebar.header("Filters")

    min_score = st.sidebar.slider(
        "Minimum Match Score",
        min_value=0,
        max_value=int(recs_df['match_score'].max()),
        value=0,
        help="Filter by recommendation relevance score"
    )

    min_price = st.sidebar.number_input(
        "Min Price (EUR)",
        min_value=0,
        value=0,
        step=10000
    )

    max_price = st.sidebar.number_input(
        "Max Price (EUR)",
        min_value=0,
        value=int(recs_df['contract_price'].max() if recs_df['contract_price'].max() > 0 else 1000000),
        step=10000
    )

    # Filter data
    filtered_df = recs_df.copy()

    if selected_company_name != "All Companies":
        filtered_df = filtered_df[filtered_df['company_name'] == selected_company_name]

    filtered_df = filtered_df[filtered_df['match_score'] >= min_score]

    if min_price > 0:
        filtered_df = filtered_df[filtered_df['contract_price'] >= min_price]

    if max_price > 0:
        filtered_df = filtered_df[filtered_df['contract_price'] <= max_price]

    if len(filtered_df) == 0:
        st.info("No recommendations match your filters. Try adjusting the criteria.")
        return

    # If showing all companies, show breakdown
    if selected_company_name == "All Companies":
        st.subheader("Recommendations by Company")
        company_stats = filtered_df.groupby('company_name').agg({
            'match_score': ['count', 'mean'],
            'contract_price': 'sum'
        }).round(2)
        company_stats.columns = ['Total Recommendations', 'Avg Score', 'Total Value']
        company_stats['Total Value'] = company_stats['Total Value'].apply(lambda x: f"€{x:,.2f}")
        st.dataframe(company_stats, use_container_width=True)

        st.markdown("---")

    # Detailed recommendations table
    st.subheader("Recommended Tenders")

    # Sort by score
    display_df = filtered_df.sort_values('match_score', ascending=False).copy()

    # Prepare display columns
    display_df['Price'] = display_df['contract_price'].apply(
        lambda x: f"€{x:,.2f}" if pd.notna(x) and x > 0 else "N/A"
    )
    display_df['Date'] = display_df['publication_date'].dt.strftime('%Y-%m-%d')
    display_df['Score'] = display_df['match_score'].astype(int)

    # Select and rename columns
    table_df = display_df[[
        'Score', 'company_name', 'contract_object', 'contracting_authority',
        'Price', 'cpv_code', 'procedure_type', 'Date'
    ]].copy()

    table_df.columns = [
        'Score', 'Company', 'Contract Object', 'Authority',
        'Price', 'CPV', 'Procedure', 'Date'
    ]

    # Display with styling
    st.dataframe(
        table_df,
        use_container_width=True,
        hide_index=True,
        height=600
    )

    # Export button
    st.markdown("---")
    csv = display_df.to_csv(index=False)
    st.download_button(
        label="Download Recommendations (CSV)",
        data=csv,
        file_name=f"recommendations_{selected_company_name.replace(' ', '_')}.csv",
        mime="text/csv"
    )


def show_catalog():
    """Show full tender catalog (original dashboard)."""
    st.title("Tender Catalog")
    st.markdown("Complete overview of all procurement opportunities")
    st.markdown("---")

    # Load data
    df = load_opportunities()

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

    # Source filter
    sources = ["All"] + sorted(df['source'].dropna().unique().tolist())
    selected_source = st.sidebar.selectbox("Data Source", sources)

    # Apply filters
    filtered_df = df.copy()
    if selected_procedure != "All":
        filtered_df = filtered_df[filtered_df['procedure_type'] == selected_procedure]
    if min_price > 0:
        filtered_df = filtered_df[filtered_df['contract_price'] >= min_price]
    if selected_source != "All":
        filtered_df = filtered_df[filtered_df['source'] == selected_source]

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


def main():
    """Main app with navigation."""
    # Sidebar navigation
    st.sidebar.title("E-Procurement Portal")
    st.sidebar.markdown("---")

    # Page selection
    page = st.sidebar.radio(
        "Navigation",
        ["Tenders of Interest", "Tender Catalog"],
        label_visibility="collapsed"
    )

    st.sidebar.markdown("---")

    # Route to appropriate page
    if page == "Tenders of Interest":
        show_tenders_of_interest()
    else:
        show_catalog()


if __name__ == "__main__":
    main()
