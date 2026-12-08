from io import BytesIO
from xml.sax.saxutils import escape
import pandas as pd
import streamlit as st
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

def tables(d):
    bat=d.groupby('batter').agg(Runs=('runs','sum'),Balls=('faced','sum'),Matches=('match','nunique')).sort_values('Runs',ascending=False)
    bat['Strike rate']=100*bat.Runs/bat.Balls.where(bat.Balls>0)
    bowl=d.groupby('bowler').agg(Wickets=('wicket','sum'),Balls=('legal','sum'),Conceded=('conceded','sum')).sort_values('Wickets',ascending=False)
    bowl['Economy']=6*bowl.Conceded/bowl.Balls.where(bowl.Balls>0)
    team=d.groupby('batting_team').agg(Runs=('total','sum'),Matches=('match','nunique')).sort_values('Runs',ascending=False)
    venue=d.groupby('venue').agg(Runs=('total','sum'),Matches=('match','nunique'))
    venue['Runs per match']=venue.Runs/venue.Matches
    return {k:v.reset_index().round(2) for k,v in [('Batting',bat),('Bowling',bowl),('Teams',team),('Venues',venue)]}

def excel_report(summary, frames):
    out=BytesIO()
    with pd.ExcelWriter(out,engine='openpyxl') as writer:
        for name,frame in {'Summary':summary,**frames}.items():
            frame.to_excel(writer,sheet_name=name,index=False)
            ws=writer.sheets[name]; ws.freeze_panes='B2'; ws.auto_filter.ref=ws.dimensions
            for cell in ws[1]:
                cell.font=Font(bold=True,color='FFFFFF'); cell.fill=PatternFill('solid',fgColor='163B54')
            for col in ws.columns:
                ws.column_dimensions[get_column_letter(col[0].column)].width=min(65,max(14,max(len(str(c.value or '')) for c in col)+2))
    return out.getvalue()

def pdf_report(summary,frames):
    out=BytesIO(); styles=getSampleStyleSheet(); story=[Paragraph('CricAnalytics Pro | Analysis Report',styles['Title']),Paragraph('Historical dataset only. Tables show the first 15 records per section; Excel includes all aggregated records.',styles['Normal'])]
    for name,frame in {'Summary':summary,**frames}.items():
        story.extend([Spacer(1,14),Paragraph(name,styles['Heading2'])])
        rows=[list(frame.columns)]+frame.head(15).fillna('N/A').astype(str).values.tolist()
        data=[[Paragraph(escape(str(v)),styles['BodyText']) for v in row] for row in rows]
        t=Table(data,repeatRows=1,colWidths=[480/len(rows[0])]*len(rows[0])); t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#DCE9F2')),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#F0F5F8')]),('VALIGN',(0,0),(-1,-1),'TOP'),('BOTTOMPADDING',(0,0),(-1,-1),6)])); story.append(t)
    SimpleDocTemplate(out,pagesize=A4,leftMargin=50,rightMargin=50).build(story); return out.getvalue()


def render_reports(d, fmt):
    st.header("Professional Reports")

    st.caption(
        "Reports respect the active format, category, "
        "season and venue filters."
    )

    frames = tables(d)

    summary = pd.DataFrame({
        "Metric": [
            "Format",
            "Matches",
            "Total runs",
            "Bowler wickets",
            "Seasons",
            "Categories",
            "Venues"
        ],
        "Value": [
            fmt,
            str(d.match.nunique()),
            str(d.total.sum()),
            str(d.wicket.sum()),
            ", ".join(sorted(d.season.astype(str).unique())),
            ", ".join(sorted(d.gender.dropna().astype(str).unique())),
            str(d.venue.nunique())
        ]
    })

    st.dataframe(summary, hide_index=True)

    for name, frame in frames.items():
        with st.expander(name):
            st.dataframe(frame, hide_index=True)

    if st.checkbox("Prepare PDF and Excel reports"):
        st.download_button(
            "Download PDF",
            pdf_report(summary, frames),
            "cricket_report.pdf",
            "application/pdf"
        )

        st.download_button(
            "Download Excel",
            excel_report(summary, frames),
            "cricket_report.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

    st.divider()
    st.subheader("Filtered Dataset Export")

    st.write(f"Available records: {len(d):,}")

    if len(d) <= 100000:
        if st.checkbox("Prepare filtered CSV"):
            st.download_button(
                "Download filtered CSV",
                d.to_csv(index=False),
                "filtered_deliveries.csv",
                "text/csv"
            )
    else:
        st.info(
            "Select fewer seasons or venues "
            "to export up to 100,000 delivery records."
        )
