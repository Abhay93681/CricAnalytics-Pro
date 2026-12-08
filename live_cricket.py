import os
from pathlib import Path
import requests
import streamlit as st
from dotenv import load_dotenv
from streamlit_autorefresh import st_autorefresh

@st.cache_data(ttl=120, show_spinner=False)
def fetch_matches(key, offset):
    response = requests.get('https://api.cricapi.com/v1/currentMatches', params={'apikey':key,'offset':offset}, timeout=20)
    response.raise_for_status()
    payload = response.json()
    if payload.get('status') != 'success':
        raise ValueError('Provider rejected the request. Check API key and quota.')
    return payload.get('data', [])

def render_live():
    st.header('🏏 Live Cricket Dashboard')
    load_dotenv(Path(__file__).resolve().parent / '.env')
    key = os.getenv('CRICKET_API_KEY')
    if not key:
        st.warning('Add CRICKET_API_KEY to .env and restart Streamlit.')
        return
    auto = st.checkbox('Auto refresh every 120 seconds', value=False)
    if auto:
        st_autorefresh(interval=120000, key='live_refresh')
    if st.button('Refresh scores'):
        fetch_matches.clear()
    status = st.selectbox('Match status', ['All','Live','Upcoming','Completed'])
    offset = st.number_input('API offset', min_value=0, step=25, value=0)
    try:
        matches = fetch_matches(key, int(offset))
    except Exception:
        st.error('Unable to fetch matches. Check internet, API key, provider availability and quota.')
        return
    count = 0
    for match in matches:
        state = 'Completed' if match.get('matchEnded') else 'Live' if match.get('matchStarted') else 'Upcoming'
        if status != 'All' and state != status:
            continue
        count += 1
        with st.container(border=True):
            st.subheader(match.get('name') or 'Cricket match')
            st.caption(f"{state} | {match.get('matchType','')} | {match.get('dateTimeGMT','')} UTC")
            st.write(match.get('venue') or 'Venue unavailable')
            for score in match.get('score') or []:
                st.write(f"{score.get('inning','Innings')}: {score.get('r','–')}/{score.get('w','–')} ({score.get('o','–')} overs)")
            st.write(match.get('status') or 'Status unavailable')
    if not count:
        st.info('No matching fixtures returned on this API page.')
    st.caption('Provider data may be delayed or incomplete. This page is independent of historical dataset filters. Auto refresh consumes API quota.')
