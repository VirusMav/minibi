import json
import duckdb
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title='MiniBI', layout='wide')
st.title('📊 MiniBI')


# ---------- Helper functions ----------
def load_file(f):
    return pd.read_csv(f) if f.name.endswith('.csv') else pd.read_excel(f)


def is_category(series):
    return not (pd.api.types.is_numeric_dtype(series)
                or pd.api.types.is_datetime64_any_dtype(series))


def build_chart(data, chart, x, y, agg):
    if chart == 'Scatter':
        return px.scatter(data, x=x, y=y)
    if chart == 'Histogram':
        return px.histogram(data, x=y)
    grouped = data.groupby(x, as_index=False)[y].agg(agg)
    if chart == 'Bar':
        return px.bar(grouped, x=x, y=y)
    if chart == 'Line':
        return px.line(grouped.sort_values(x), x=x, y=y)
    return px.pie(grouped, names=x, values=y)


# ---------- Load data ----------
files = st.sidebar.file_uploader(
    'Upload CSV or Excel files', type=['csv', 'xlsx'],
    accept_multiple_files=True)

tables = {}
for f in files:
    name = f.name.rsplit('.', 1)[0].replace(' ', '_').replace('-', '_')
    tables[name] = load_file(f)

# tables created later with SQL (Step 6) are added here
tables.update(st.session_state.get('saved_tables', {}))

if not tables:
    st.info('👈 Upload one or more CSV or Excel files to start.')
    st.stop()

active = st.sidebar.selectbox('Active table', list(tables))
df = tables[active].copy()

# ---------- Slicers (filters) ----------
st.sidebar.header('Filters')
filter_cols = [c for c in df.columns
               if is_category(df[c]) and df[c].nunique() <= 20][:4]
for col in filter_cols:
    options = sorted(df[col].dropna().unique(), key=str)
    picked = st.sidebar.multiselect(col, options, key=f'flt_{active}_{col}')
    if picked:
        df = df[df[col].isin(picked)]

num_cols = df.select_dtypes(include='number').columns.tolist()

# ---------- Tabs ----------
tab_explore, tab_sql, tab_dash = st.tabs(['Explore', 'SQL and Joins', 'Dashboard'])

with tab_explore:
    if not num_cols:
        st.warning('This table has no numeric columns.')
    else:
        kpi_col = st.selectbox('KPI column', num_cols)
        k1, k2, k3 = st.columns(3)
        k1.metric('Rows', f'{len(df):,}')
        k2.metric(f'Total {kpi_col}', f'{df[kpi_col].sum():,.2f}')
        k3.metric(f'Average {kpi_col}', f'{df[kpi_col].mean():,.2f}')

        st.subheader('Chart builder')
        a, b, c, d = st.columns(4)
        chart = a.selectbox('Chart', ['Bar', 'Line', 'Pie', 'Scatter', 'Histogram'])
        x = b.selectbox('X axis', df.columns)
        y = c.selectbox('Y axis', num_cols)
        agg = d.selectbox('Aggregate', ['sum', 'mean', 'count', 'max', 'min'])

        st.plotly_chart(build_chart(df, chart, x, y, agg))

        title = st.text_input('Chart title', f'{agg} of {y} by {x}')
        if st.button('📌 Pin to dashboard'):
            st.session_state.setdefault('pins', []).append(
                {'table': active, 'chart': chart, 'x': x,
                 'y': y, 'agg': agg, 'title': title})
            st.success('Pinned! Open the Dashboard tab to see it.')

    with st.expander('View data'):
        st.dataframe(df)

with tab_sql:
    st.caption('Every table is available by its file name. '
               'Example: SELECT * FROM sales LIMIT 10')
    st.write('Tables:', ', '.join(tables))

    query = st.text_area('SQL query (DuckDB)',
                         f'SELECT * FROM {active} LIMIT 10', height=180)

    if st.button('Run query'):
        try:
            con = duckdb.connect()
            for tname, tdf in tables.items():
                con.register(tname, tdf)
            st.session_state['sql_result'] = con.execute(query).df()
        except Exception as e:
            st.error(f'Query failed: {e}')

    result = st.session_state.get('sql_result')
    if result is not None:
        st.dataframe(result)
        new_name = st.text_input('Save this result as a table named', 'sales_full')
        if st.button('Save as table'):
            st.session_state.setdefault('saved_tables', {})[new_name] = result
            st.rerun()

with tab_dash:
    pins = st.session_state.setdefault('pins', [])

    if not pins:
        st.info('No charts pinned yet. Build one in the Explore tab and click Pin.')
    else:
        per_row = st.radio('Charts per row', [1, 2], index=1, horizontal=True)
        for start in range(0, len(pins), per_row):
            row = st.columns(per_row)
            for offset, pin in enumerate(pins[start:start + per_row]):
                idx = start + offset
                with row[offset]:
                    st.subheader(pin['title'])
                    if pin['table'] in tables:
                        fig = build_chart(tables[pin['table']], pin['chart'],
                                          pin['x'], pin['y'], pin['agg'])
                        st.plotly_chart(fig, key=f'pin_{idx}')
                    else:
                        st.warning(f"Table '{pin['table']}' is not loaded.")
                    if st.button('Remove', key=f'rm_{idx}'):
                        pins.pop(idx)
                        st.rerun()

        # ---- Export as a standalone HTML page ----
        parts = []
        for i, pin in enumerate(pins):
            if pin['table'] in tables:
                fig = build_chart(tables[pin['table']], pin['chart'],
                                  pin['x'], pin['y'], pin['agg'])
                fig.update_layout(title=pin['title'])
                parts.append(fig.to_html(full_html=False,
                                         include_plotlyjs='cdn' if i == 0 else False))
        html = '<html><body><h1>MiniBI Dashboard</h1>' + ''.join(parts) + '</body></html>'
        st.download_button('⬇️ Export as HTML', html, 'dashboard.html', 'text/html')

    # ---- Save and load the layout ----
    st.download_button('💾 Save layout (JSON)', json.dumps(pins, indent=2),
                       'dashboard.json', 'application/json')
    layout_file = st.file_uploader('Load a saved layout', type='json', key='layout_up')
    if layout_file is not None and st.button('Load layout'):
        st.session_state['pins'] = json.load(layout_file)
        st.rerun()