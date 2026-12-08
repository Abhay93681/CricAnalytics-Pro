from pathlib import Path
import pandas as pd
import streamlit as st
import joblib
ROOT=Path(__file__).resolve().parent
PAGES=['Match Winner Prediction','Final Score Prediction','Player Performance Prediction','Model Evaluation']
@st.cache_resource
def load_model(path,mtime): return joblib.load(path)
def render(page,fmt):
    st.header(page)
    if fmt=='All': st.info('Select a single format.'); return
    files=sorted((ROOT/'models').glob(f'{fmt}_*.joblib'))
    if not files: st.info('Run python train_models.py first.'); return
    genders=sorted({p.stem.split('_')[1] for p in files}); gender=st.selectbox('Model category',genders)
    if page=='Model Evaluation':
        for p in files:
            if not p.stem.startswith(f'{fmt}_{gender}_'): continue
            a=load_model(str(p),p.stat().st_mtime); st.subheader(p.stem); st.write(a['metrics']); st.caption(f"Training rows: {a['train_rows']} | Test rows: {a['test_rows']} | Holdout starts {a['cutoff']}")
        return
    kind=dict(zip(PAGES[:3],['winner','score','player']))[page]; p=ROOT/'models'/f'{fmt}_{gender}_{kind}.joblib'
    if not p.exists(): st.info('No trained model for this format and category. Test score prediction is not implemented.'); return
    a=load_model(str(p),p.stat().st_mtime); values={}
    with st.form('prediction'):
        for c in a['features']:
            if c in a['options']: values[c]=st.selectbox(c.replace('_',' ').title(),a['options'][c])
            else: values[c]=st.number_input(c.title(),min_value=0,max_value={'balls':299 if fmt=='ODI' else 119,'lost':9,'score':1000}[c],value=0)
        submit=st.form_submit_button('Predict')
    if submit:
        if kind=='winner' and (values['team1']==values['team2'] or values['toss_winner'] not in [values['team1'],values['team2']]): st.error('Choose different teams and a valid toss winner.'); return
        if kind!='winner' and values['batting_team']==values['bowling_team']: st.error('Choose different teams.'); return
        if kind=='score' and values['balls']<12: st.error('Enter at least 12 legal balls.'); return
        x=pd.DataFrame([values]); model=a['model']
        if kind=='winner':
            st.bar_chart(pd.Series(model.predict_proba(x)[0],index=model.classes_)); st.caption('Conditional on modeled outcomes; ties and no-results excluded.')
        else:
            v=float(model.predict(x)[0]); st.metric('Estimated runs',round(max(values.get('score',0),v)))
        st.caption('Historical statistical estimate, not a guaranteed outcome. Player runs are conditional on batting; team membership is not validated.')
