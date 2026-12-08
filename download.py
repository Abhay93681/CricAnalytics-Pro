import csv
import io
import json
import shutil
import urllib.request
import zipfile
from pathlib import Path

DATA = Path(__file__).resolve().parent / 'data'
DATA.mkdir(exist_ok=True)
ARCHIVES = [('ipl_json','IPL'), ('tests_json','Test'), ('odis_json','ODI'), ('t20s_json','T20I')]
DELIVERY = 'match format season gender venue batting_team bowling_team batter bowler over runs total legal faced conceded wicket dismissal date innings delivery wickets_lost player_dismissed non_striker'.split()
MATCH = 'match format season gender date venue team1 team2 toss_winner toss_decision winner result tournament match_type scheduled_overs'.split()
CREDIT = {'bowled','caught','caught and bowled','lbw','stumped','hit wicket'}
NOT_OUT = {'retired hurt','retired not out'}

def main():
    dp, mp = DATA/'deliveries.tmp', DATA/'matches.tmp'
    with dp.open('w', newline='', encoding='utf-8') as df, mp.open('w', newline='', encoding='utf-8') as mf:
        dw, mw = csv.DictWriter(df, fieldnames=DELIVERY), csv.DictWriter(mf, fieldnames=MATCH)
        dw.writeheader(); mw.writeheader()
        for archive, fmt in ARCHIVES:
            print('Downloading', archive, flush=True)
            with urllib.request.urlopen('https://cricsheet.org/downloads/'+archive+'.zip', timeout=180) as response:
                payload = response.read()
            count = 0
            with zipfile.ZipFile(io.BytesIO(payload)) as z:
                for name in z.namelist():
                    if not name.endswith('.json'): continue
                    m = json.loads(z.read(name)); i = m['info']
                    teams = i.get('teams', [])
                    if len(teams) != 2: continue
                    dates = i.get('dates', []); date = str(dates[0]) if dates else ''
                    match = Path(name).name
                    common = dict(match=match, format=fmt, season=i.get('season'), gender=i.get('gender'), venue=i.get('venue'), date=date)
                    toss = i.get('toss', {}); outcome = i.get('outcome', {}); event = i.get('event', {})
                    mw.writerow(dict(**common, team1=teams[0], team2=teams[1], toss_winner=toss.get('winner'), toss_decision=toss.get('decision'), winner=outcome.get('winner'), result=outcome.get('result', 'win' if outcome.get('winner') else 'unknown'), tournament=event.get('name'), match_type=i.get('match_type'), scheduled_overs=i.get('overs')))
                    for n, inn in enumerate(m.get('innings', []), 1):
                        if inn.get('super_over'): continue
                        team = inn['team']; opp = next(t for t in teams if t != team)
                        seq = 0
                        for over in inn['overs']:
                            for d in over['deliveries']:
                                seq += 1
                                e = d.get('extras', {}); r = d['runs']; wk = d.get('wickets', [])
                                outs = [x for x in wk if x['kind'] not in NOT_OUT]
                                dw.writerow(dict(**common, batting_team=team, bowling_team=opp, batter=d['batter'], bowler=d['bowler'], over=over['over'], runs=r['batter'], total=r['total'], legal=int(not(e.get('wides') or e.get('noballs'))), faced=int(not e.get('wides')), conceded=r['batter']+e.get('wides',0)+e.get('noballs',0), wicket=sum(x['kind'] in CREDIT for x in wk), dismissal=sum(x['player_out']==d['batter'] for x in outs), innings=n, delivery=seq, wickets_lost=len(outs), player_dismissed='|'.join(x['player_out'] for x in outs), non_striker=d.get('non_striker')))
                    count += 1
            print(f'{fmt}: {count} matches processed', flush=True)
            if not count: raise RuntimeError(f'No matches in {archive}')
    for tmp, name in [(dp,'deliveries.csv'),(mp,'matches.csv')]:
        dest = DATA/name
        if dest.exists() and not (DATA/(name+'.bak')).exists(): shutil.copy2(dest, DATA/(name+'.bak'))
        tmp.replace(dest)
    print('Completed: data/deliveries.csv and data/matches.csv')

if __name__ == '__main__':
    main()
