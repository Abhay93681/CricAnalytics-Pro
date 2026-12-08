from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st
from predictions import PAGES, render
from live_cricket import render_live
from reports import render_reports
from ai_assistant import render_assistant
from intelligence import PAGES as INT_PAGES, render_intelligence

st.set_page_config(page_title='CricAnalytics Pro', page_icon='🏏', layout='wide')
st.markdown('''<style>
[data-testid="stAppViewContainer"] {background: #0b1220;color:#e2e8f0;}
[data-testid="stSidebar"] {background:#111c30;}
[data-testid="stMetric"] {background:linear-gradient(135deg,#142238,#15394a);border:1px solid #29405c;border-radius:16px;padding:18px;box-shadow:0 6px 20px #0003;}
[data-testid="stMetricValue"] {color:#4ade80;}
[data-testid="stSidebar"] [role="radiogroup"] {gap:6px;}
h1,h2,h3 {letter-spacing:-0.025em;}
</style>''',unsafe_allow_html=True)
st.title('🏏 CricAnalytics Pro')
st.caption('CRICKET INTELLIGENCE  /  Historical data analytics')
mode=st.sidebar.radio('Cricket mode',['IPL','International'])
fmt='IPL' if mode=='IPL' else st.sidebar.selectbox('Format',['Test','ODI','T20I','All'])
page=st.sidebar.radio('Analytics',['Overview','Live Cricket','AI Cricket Assistant','Professional Reports','Batting','Bowling','Teams','Match and phase trends','Venues','Auction','Squads','Player comparison','Data explorer']+PAGES+INT_PAGES)
if page == 'Live Cricket':
    render_live()
    st.stop()
if page in PAGES:
    render(page,fmt)
    st.stop()

# Optimized Parquet data loader
DATA_DIR = Path(__file__).resolve().parent / "data"

p = DATA_DIR / "deliveries.parquet"

u = st.sidebar.file_uploader(
    "Upload normalized deliveries CSV",
    type=["csv"]
)

@st.cache_data(max_entries=1, show_spinner=False)
def load_parquet(path, selected_format, mtime):
    formats = (
        ["Test", "ODI", "T20I"]
        if selected_format == "All"
        else [selected_format]
    )

    return pd.read_parquet(
        path,
        engine="pyarrow",
        filters=[("format", "in", formats)]
    )

if u is None and not p.exists():
    st.error("deliveries.parquet is missing.")
    st.info("Run python convert_data.py first.")
    st.stop()

try:
    with st.spinner("Loading cricket dataset..."):
        if u is not None:
            d = pd.read_csv(u)
        else:
            d = load_parquet(
                str(p),
                fmt,
                p.stat().st_mtime_ns
            )

except Exception as e:
    st.error(f"Cannot read dataset: {e}")
    st.stop()

required={'match','format','season','gender','venue','batting_team','bowling_team','batter','bowler','over','runs','total','legal','faced','conceded','wicket','dismissal'}
if not required.issubset(d.columns): st.error('Missing columns: '+', '.join(sorted(required-set(d.columns)))); st.stop()
for c in ['over','runs','total','legal','faced','conceded','wicket','dismissal']:
    d[c]=pd.to_numeric(d[c],errors='coerce')
if d[list(['over','runs','total','legal','faced','conceded','wicket','dismissal'])].isna().any().any():
    st.error('Invalid or missing numeric delivery values. Check source data.'); st.stop()
d=d[d['format'].eq(fmt) if fmt!='All' else d['format'].isin(['Test','ODI','T20I'])]
g=st.sidebar.selectbox('Category',['All']+sorted(d.gender.dropna().unique().tolist()))
if g!='All': d=d[d.gender==g]
d=d.copy(); d['season']=d.season.astype(str)
seasons=sorted(d.season.unique()); s=st.sidebar.multiselect('Season',seasons)
if s: d=d[d.season.isin(s)]
venues=st.sidebar.multiselect('Venue',sorted(d.venue.dropna().unique()))
if venues: d=d[d.venue.isin(venues)]
if d.empty: st.warning('No matching records'); st.stop()
st.caption(f'{mode} · {fmt} · {d.match.nunique():,} matches in selected dataset')
if fmt=='All': st.info('Aggregate view mixes formats. Select one format for comparable rate statistics.')
def ratio(a,b): return a.div(b.replace(0,float('nan')))
def batting(x):
    x=x.assign(Fours=x.runs.eq(4),Sixes=x.runs.eq(6),Dots=x.runs.eq(0)&x.faced.eq(1))
    a=x.groupby('batter').agg(Runs=('runs','sum'),Balls=('faced','sum'),Dismissals=('dismissal','sum'),Fours=('Fours','sum'),Sixes=('Sixes','sum'),Dots=('Dots','sum'),Matches=('match','nunique'))
    a['Average']=ratio(a.Runs,a.Dismissals); a['Strike rate']=100*ratio(a.Runs,a.Balls); a['Dot %']=100*ratio(a.Dots,a.Balls)
    return a.reset_index()
def bowling(x):
    x=x.assign(Dots=x.legal.eq(1)&x.total.eq(0))
    a=x.groupby('bowler').agg(Wickets=('wicket','sum'),Balls=('legal','sum'),Conceded=('conceded','sum'),Dots=('Dots','sum'),Matches=('match','nunique'))
    a['Economy']=6*ratio(a.Conceded,a.Balls); a['Average']=ratio(a.Conceded,a.Wickets); a['Strike rate']=ratio(a.Balls,a.Wickets); a['Dot %']=100*ratio(a.Dots,a.Balls)
    return a.reset_index()
def chart(fig):
    fig.update_layout(template='plotly_dark',paper_bgcolor='#0b1220',plot_bgcolor='#111c30',margin=dict(t=45,b=30,l=20,r=20)); st.plotly_chart(fig,use_container_width=True)
def show(a,key,value,rank=True):
    if a.empty: st.info('No qualifying records'); return
    b=a.nlargest(15,value) if rank else a
    chart(px.bar(b,x=key,y=value,color=value,color_continuous_scale='Teal',title=value+' by '+key))
    st.dataframe(a.round(2),use_container_width=True,hide_index=True)
    st.download_button('Download CSV',a.to_csv(index=False),'analysis.csv')
if page == 'Professional Reports':
    render_reports(d, fmt)
elif page == 'AI Cricket Assistant':
    render_assistant(d, fmt)
elif page in INT_PAGES or page in ['Auction','Squads','Teams']:
    render_intelligence(page,d,fmt)
elif page=='Overview':
    for c,(k,v) in zip(st.columns(4), [('Matches',d.match.nunique()),('Runs',d.total.sum()),('Bowler wickets',d.wicket.sum()),('Players',len(set(d.batter.dropna())|set(d.bowler.dropna())))]): c.metric(k,f'{int(v):,}')
    a=d.groupby('season').agg(Runs=('total','sum'),Matches=('match','nunique')).reset_index().sort_values('season'); a['Runs per match']=ratio(a.Runs,a.Matches)
    chart(px.line(a,x='season',y='Runs',markers=True,title='Season scoring totals').update_xaxes(type='category'))
    chart(px.bar(a,x='season',y='Matches',title='Dataset coverage by season').update_xaxes(type='category'))
    c1,c2=st.columns(2)
    with c1: chart(px.bar(batting(d).nlargest(10,'Runs'),x='Runs',y='batter',orientation='h',title='Leading batters'))
    with c2: chart(px.bar(bowling(d).nlargest(10,'Wickets'),x='Wickets',y='bowler',orientation='h',title='Leading bowlers'))
    st.dataframe(a,hide_index=True); st.caption('Only recorded matches are counted. Season gaps or partial seasons may reflect incomplete coverage.')
elif page=='Batting':
    a=batting(d); minimum=st.number_input('Minimum balls faced',min_value=0,value=30); a=a[a.Balls>=minimum]; metric=st.selectbox('Metric',['Runs','Average','Strike rate','Fours','Sixes','Dot %']); show(a,'batter',metric); st.caption('Boundary counts inferred from batter runs; rare non-boundary fours/sixes cannot be identified with this schema.')
elif page=='Bowling':
    a=bowling(d); minimum=st.number_input('Minimum legal balls',min_value=0,value=30); a=a[a.Balls>=minimum]; metric=st.selectbox('Metric',['Wickets','Economy','Average','Strike rate','Dot %']); show(a,'bowler',metric) if metric not in ['Economy','Average','Strike rate'] else show(a.dropna(subset=[metric]).nsmallest(15,metric),'bowler',metric,False)
elif page=='Teams':
    a=d.groupby('batting_team').agg(Runs=('total','sum'),Matches=('match','nunique'),Balls=('legal','sum')).reset_index(); a['Run rate']=6*ratio(a.Runs,a.Balls); show(a,'batting_team','Runs'); st.info('Win percentages require match-result metadata.')
elif page=='Venues':
    a=d.groupby('venue').agg(Runs=('total','sum'),Matches=('match','nunique')).reset_index(); a['Runs per match']=ratio(a.Runs,a.Matches); show(a,'venue',st.selectbox('Metric',['Runs','Matches','Runs per match'])); st.caption('Runs per match is not average innings score.')
elif page=='Match and phase trends':
    if fmt=='All': st.info('Select a single format.')
    elif fmt=='Test': show(d.groupby('over').total.mean().reset_index(),'over','total',False)
    else:
        a,b=(10,40) if fmt=='ODI' else (6,15); x=d.assign(phase=pd.cut(d.over,[-1,a-1,b-1,1000],labels=['Powerplay','Middle','Death'])); a=x.groupby('phase',observed=True).agg(Runs=('total','sum'),Balls=('legal','sum'),Bowler_wickets=('wicket','sum')).reset_index(); a['Run rate']=6*ratio(a.Runs,a.Balls); show(a,'phase','Run rate',False); st.caption('Standard innings phases; shortened innings and historical rule changes are not adjusted.')
elif page=='Player comparison':
    role=st.radio('Role',['Batting','Bowling'],horizontal=True); key='batter' if role=='Batting' else 'bowler'; players=st.multiselect('Select players',sorted(d[key].dropna().unique())); a=(batting if role=='Batting' else bowling)(d[d[key].isin(players)]); show(a,key,'Runs' if role=='Batting' else 'Wickets',False)
elif page in ['Auction','Squads']:
    if page=='Auction' and mode!='IPL': st.info('Auction analytics applies to IPL only.'); st.stop()
    f=st.file_uploader('Upload verified '+page.lower()+' CSV',type='csv',key=page)
    if f is not None: st.dataframe(pd.read_csv(f),use_container_width=True)
    else: st.info('Separate verified dataset required.')

elif page == "Data explorer":
    st.header("Cricket Data Explorer")

    st.caption(
        "Explore the selected historical cricket dataset."
    )

    c1, c2, c3 = st.columns(3)

    c1.metric("Total Records", f"{len(d):,}")
    c2.metric("Total Columns", len(d.columns))
    c3.metric("Matches", f"{d.match.nunique():,}")

    st.dataframe(
        d.head(10000),
        use_container_width=True,
        hide_index=True
    )

    st.caption("Preview limited to 10,000 records.")

    if len(d) <= 100000:
        if st.checkbox("Prepare CSV export"):
            st.download_button(
                "Download filtered data",
                d.to_csv(index=False),
                "deliveries.csv",
                "text/csv"
            )
    else:
        st.info(
            "Apply season or venue filters to "
            "download up to 100,000 records."
        )
