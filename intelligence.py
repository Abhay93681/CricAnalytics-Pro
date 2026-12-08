from pathlib import Path
import pandas as pd
import streamlit as st
import plotly.express as px

PAGES = ['Head-to-head & toss','Tournament analytics','Recent player form','Best Playing XI']
ROOT = Path(__file__).resolve().parent / 'data'

def table(a, name):
    st.dataframe(a, hide_index=True, use_container_width=True)
    st.download_button('Download CSV', a.to_csv(index=False), name+'.csv', key=name)

def metadata(d):
    if not (ROOT/'matches.csv').exists():
        st.warning('matches.csv is missing'); return pd.DataFrame()
    m=pd.read_csv(ROOT/'matches.csv',dtype={'match':str})
    return m[m.match.isin(d.match.astype(str))].drop_duplicates('match').copy()

def teams(m):
    a=pd.concat([m.assign(Team=m.team1),m.assign(Team=m.team2)])
    a['Wins']=a.Team.eq(a.winner).astype(int)
    a['Losses']=(a.winner.notna() & a.Team.ne(a.winner)).astype(int)
    r=a.groupby('Team').agg(Matches=('match','nunique'),Wins=('Wins','sum'),Losses=('Losses','sum')).reset_index()
    r['Other results']=r.Matches-r.Wins-r.Losses
    r['Win %']=(100*r.Wins/r.Matches).round(2)
    return r.sort_values('Wins',ascending=False)

def optional(name, columns):
    f=st.file_uploader('Upload verified '+name+' CSV',type='csv',key=name)
    p=ROOT/(name+'.csv')
    if f is None and not p.exists():
        st.info('Provide verified data with these columns: '+', '.join(columns))
        st.download_button('Download empty CSV template',','.join(columns)+'\n',name+'_template.csv'); return None
    try: a=pd.read_csv(f if f is not None else p,dtype={'season':str})
    except Exception as e: st.error(str(e)); return None
    if not set(columns)<=set(a.columns): st.error('Missing columns: '+', '.join(set(columns)-set(a.columns))); return None
    return a

def squad(d):
    a=optional('squads',['season','format','gender','team','player','role','nationality','overseas'])
    if a is None: return None
    a=a[a.format.isin(d.format.unique()) & a.season.isin(d.season.astype(str).unique()) & a.gender.isin(d.gender.unique())]
    return a

def render_intelligence(page,d,fmt):
    st.header(page)
    if page=='Auction':
        if fmt!='IPL': st.info('IPL only'); return
        a=optional('auctions',['season','team','player','role','nationality','base_price_inr','sold_price_inr','status'])
        if a is None:return
        a=a[a.season.isin(d.season.astype(str).unique())].copy()
        a['sold_price_inr']=pd.to_numeric(a.sold_price_inr,errors='coerce')
        sold=a[a.status.astype(str).str.lower().eq('sold') & a.sold_price_inr.gt(0)].copy()
        sold['Price crore']=sold.sold_price_inr/1e7
        st.plotly_chart(px.bar(sold.groupby('team',as_index=False)['Price crore'].sum(),x='team',y='Price crore',title='Recorded auction spending'))
        b=d.groupby(['season','batting_team','batter'],as_index=False).runs.sum().rename(columns={'batting_team':'team','batter':'player'})
        w=d.groupby(['season','bowling_team','bowler'],as_index=False).wicket.sum().rename(columns={'bowling_team':'team','bowler':'player'})
        sold=sold.merge(b,on=['season','team','player'],how='left').merge(w,on=['season','team','player'],how='left')
        sold['INR per run']=sold.sold_price_inr/sold.runs.where(sold.runs>=100)
        sold['INR per wicket']=sold.sold_price_inr/sold.wicket.where(sold.wicket>=5)
        st.caption('Same-season recorded performance; minimum 100 runs or 5 wickets. Exact player/team names must match. Auction price is not necessarily salary.')
        table(sold.sort_values('sold_price_inr',ascending=False),'auction'); table(a,'auction_all'); return
    if page in ['Squads','Best Playing XI']:
        a=squad(d)
        if a is None:return
        if a.empty: st.info('No matching squad records');return
        season=st.selectbox('Squad season',sorted(a.season.unique())); a=a[a.season.eq(season)]
        team=st.selectbox('Squad team',sorted(a.team.dropna().unique())); a=a[a.team.eq(team)].drop_duplicates('player').copy()
        if page=='Squads':
            st.plotly_chart(px.pie(a,names='role',title='Squad roles')); table(a,'squad');return
        if fmt=='All':st.info('Select one format');return
        from scipy.optimize import milp, Bounds, LinearConstraint
        import numpy as np
        a['role']=a.role.astype(str).str.lower().str.strip()
        if not a.role.isin(['batter','bowler','all-rounder','wicketkeeper']).all():st.error('Use roles batter, bowler, all-rounder, wicketkeeper');return
        # Historical form before selected season, avoiding same-season hindsight.
        year=pd.to_numeric(d.season.astype(str).str.extract(r'(\d{4})')[0],errors='coerce'); cutoff=int(str(season)[:4]); hist=d[year<cutoff]
        b=hist.groupby('batter').runs.sum(); w=hist.groupby('bowler').wicket.sum()
        a['Runs']=a.player.map(b).fillna(0); a['Wickets']=a.player.map(w).fillna(0)
        if not (a.Runs.gt(0)|a.Wickets.gt(0)).any():st.info('Select earlier seasons in sidebar too, to supply historical performance.');return
        a['Score']=a.Runs/(max(a.Runs.max(),1))+a.Wickets/(max(a.Wickets.max(),1))
        rows=[np.ones(len(a)),a.role.eq('wicketkeeper'),a.role.isin(['batter','wicketkeeper','all-rounder']),a.role.isin(['bowler','all-rounder'])]; lo=[11,1,5,5]; hi=[11,np.inf,np.inf,np.inf]
        if fmt=='IPL':
            overseas=a.overseas.astype(str).str.lower().map({'true':1,'false':0,'1':1,'0':0,'yes':1,'no':0})
            if overseas.isna().any():st.error('Overseas must be yes/no or 1/0');return
            rows.append(overseas);lo.append(0);hi.append(4)
        res=milp(-a.Score.to_numpy(),integrality=np.ones(len(a)),bounds=Bounds(0,1),constraints=LinearConstraint(np.asarray(rows,dtype=float),lo,hi))
        if not res.success:st.warning('No feasible XI for these squad constraints');return
        st.caption('Heuristic XI based on recorded earlier-season runs and wickets; not an official lineup. Venue filters affect history.');table(a.loc[res.x>.5].sort_values('Score',ascending=False),'playing_xi');return
    if page=='Recent player form':
        role=st.radio('Role',['Batting','Bowling']); key='batter' if role=='Batting' else 'bowler'; metric='runs' if role=='Batting' else 'wicket'
        player=st.selectbox('Player',sorted(d[key].dropna().unique())); x=d[d[key].eq(player)].groupby(['date','match'],as_index=False)[metric].sum().sort_values(['date','match']).tail(10)
        st.plotly_chart(px.line(x,x='date',y=metric,markers=True,title='Last 10 recorded appearances'));table(x,'recent_form');return
    m=metadata(d)
    if m.empty:st.info('No matching match metadata');return
    if page=='Tournament analytics':
        opts=sorted(m.tournament.dropna().unique()); selected=st.selectbox('Tournament', ['All']+opts)
        if selected!='All':m=m[m.tournament.eq(selected)]
        table(teams(m),'tournament_teams'); table(m[['date','season','tournament','team1','team2','winner','result']],'tournament_matches');return
    if page=='Teams':
        a=teams(m);st.plotly_chart(px.bar(a,x='Team',y='Win %'));table(a,'team_results');return
    opts=sorted(set(m.team1.dropna())|set(m.team2.dropna()))
    if len(opts)<2:st.info('Two teams required');return
    t1=st.selectbox('Team 1',opts);t2=st.selectbox('Team 2',[x for x in opts if x!=t1]);x=m[(m.team1.eq(t1)&m.team2.eq(t2))|(m.team1.eq(t2)&m.team2.eq(t1))]
    table(teams(x),'head_to_head'); x=x.assign(Toss_win_match=x.toss_winner.eq(x.winner)&x.winner.notna()); a=x[x.winner.notna()&x.toss_winner.notna()].groupby('toss_decision').Toss_win_match.agg(['size','mean']).reset_index();a['Win %']=100*a['mean'];table(a,'toss');st.caption('Toss winner win rate among matches with recorded winner and toss; association, not causal effect.')
