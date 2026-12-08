from pathlib import Path
import pandas as pd
import numpy as np
import joblib
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.pipeline import make_pipeline
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.metrics import accuracy_score, f1_score, mean_absolute_error, mean_squared_error, r2_score
ROOT=Path(__file__).resolve().parent
MODELS=ROOT/'models'
MODELS.mkdir(exist_ok=True)

def fit(data, features, target, name, classification=False):
    data=data.dropna(subset=features+[target,'date']).sort_values('date')
    dates=data.date.unique()
    if len(dates)<10 or len(data)<50: return
    cutoff=dates[int(len(dates)*.8)]
    train=data[data.date<cutoff]; test=data[data.date>=cutoff]
    if classification and train[target].nunique()<2: return
    cats=[c for c in features if not pd.api.types.is_numeric_dtype(data[c])]; nums=[c for c in features if c not in cats]
    prep=ColumnTransformer([('cat',OneHotEncoder(handle_unknown='ignore'),cats),('num','passthrough',nums)])
    estimator=(RandomForestClassifier if classification else RandomForestRegressor)(n_estimators=80,min_samples_leaf=5,n_jobs=-1,random_state=42,max_depth=16)
    model=make_pipeline(prep,estimator); model.fit(train[features],train[target]); pred=model.predict(test[features])
    metrics={'Accuracy':accuracy_score(test[target],pred),'F1 (macro)':f1_score(test[target],pred,average='macro')} if classification else {'MAE':mean_absolute_error(test[target],pred),'RMSE':mean_squared_error(test[target],pred)**.5,'R²':r2_score(test[target],pred)}
    options={c:sorted(train[c].unique().tolist()) for c in cats}
    joblib.dump(dict(model=model,features=features,options=options,metrics=metrics,train_rows=len(train),test_rows=len(test),cutoff=str(cutoff)),MODELS/f'{name}.joblib'); print(name,metrics,flush=True)

def main():
   

    m = pd.read_csv(ROOT / "data/matches.csv")

    d = pd.read_parquet(
        ROOT / "data/deliveries.parquet",
        columns=[
            "match",
            "format",
            "gender",
            "date",
            "innings",
            "delivery",
            "batting_team",
            "bowling_team",
            "venue",
            "total",
            "legal",
            "wickets_lost",
            "batter",
            "runs"
        ],
        engine="pyarrow"
    )


    for (fmt,gender),matches in m.groupby(['format','gender']):
        tag=f'{fmt}_{gender}'; x=matches.copy(); x['outcome']=np.where(x.winner.eq(x.team1),'Team 1',np.where(x.winner.eq(x.team2),'Team 2',np.where(x.result.eq('draw'),'Draw','Other'))); x=x[x.outcome.ne('Other')]
        fit(x,['team1','team2','venue','toss_winner','toss_decision'],'outcome',tag+'_winner',True)
        b=d[(d.format==fmt)&(d.gender==gender)].copy(); b=b.sort_values(['match','innings','delivery']); keys=['match','innings']; gr=b.groupby(keys); b['score']=gr.total.cumsum(); b['balls']=gr.legal.cumsum(); b['lost']=gr.wickets_lost.cumsum(); b['final']=gr.total.transform('sum')
        if fmt!='Test':
            limit=300 if fmt=='ODI' else 120
            q=b[(b.innings==1)&(b.legal==1)&(b.balls%12==0)&(b.balls<limit)&(b.lost<10)].copy(); q=q.merge(matches[['match','scheduled_overs']].drop_duplicates('match'),on='match'); q=q[q.scheduled_overs.eq(limit/6)]
            fit(q,['batting_team','bowling_team','venue','score','balls','lost'],'final',tag+'_score')
        p=b.groupby(['match','date','batter','batting_team','bowling_team','venue'],dropna=False).runs.sum().reset_index(); fit(p,['batter','batting_team','bowling_team','venue'],'runs',tag+'_player')
if __name__=='__main__': main()
