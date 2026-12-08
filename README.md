# CricAnalytics Pro — starter implementation
Run from this directory:

    pip install -r requirements.txt
    python download.py
    streamlit run app.py

Data source: https://cricsheet.org/downloads/ . Internet required for download. Coverage depends on source archives. No data bundled. The normalized CSV excludes super overs. Auction and squad CSV viewers require separate verified data. This starter does not implement ML, full squad optimization, AI assistant, complete match results, report export or all requested advanced metrics. Batting dismissals are attributed only when the dismissed player is the striker, so non-striker run-outs are not included in averages. Venue totals are aggregate runs, not pitch ratings. ODI phase bins are modern analytical bins, not historical powerplay rules. Test over charts are not session analysis. No live data. Download and UI execution have not been verified in this environment.
