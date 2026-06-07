# ============================================================
# BANK SERVER EOL/EOS CHECKER — STREAMLIT PORTAL
# ============================================================

import streamlit as st
import pandas as pd
import requests
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('Agg')
import io
from datetime import datetime, date

# PDF
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer,
                                 Table, TableStyle, HRFlowable)
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.platypus import Image as RLImage

# ── Page Config ──────────────────────────────────────────────
st.set_page_config(
    page_title="Bank Server EOL Checker",
    page_icon="🏦",
    layout="wide"
)

# ── Password Protection ──────────────────────────────────────
def check_password():
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False

    if not st.session_state.authenticated:
        st.markdown("""
            <div style='text-align:center; padding: 60px 0 20px 0'>
                <h1 style='color:#1B3A6B; font-size:2.2rem'>🏦 Bank Server EOL Checker</h1>
                <p style='color:#666; font-size:1rem'>Internal Use Only — Authorized Personnel</p>
            </div>
        """, unsafe_allow_html=True)

        col1, col2, col3 = st.columns([1,1.2,1])
        with col2:
            password = st.text_input("Enter Access Password", type="password")
            login    = st.button("Login", use_container_width=True)
            if login:
                if password == st.secrets["APP_PASSWORD"]:
                    st.session_state.authenticated = True
                    st.rerun()
                else:
                    st.error("Incorrect password. Please try again.")
        return False
    return True

# ── OS Mapping ───────────────────────────────────────────────
OS_MAP = {
    "windows server": "windows-server",
    "ubuntu":         "ubuntu",
    "centos":         "centos",
    "rhel":           "rhel",
    "debian":         "debian",
}

UPGRADE_MAP = {
    "windows server|2008":    "Upgrade to Windows Server 2022",
    "windows server|2008 r2": "Upgrade to Windows Server 2022",
    "windows server|2012":    "Upgrade to Windows Server 2022",
    "windows server|2012 r2": "Upgrade to Windows Server 2022",
    "windows server|2016":    "Consider upgrading to Windows Server 2022",
    "windows server|2019":    "Plan upgrade to Windows Server 2025",
    "ubuntu|14.04":           "Upgrade to Ubuntu 24.04 LTS",
    "ubuntu|16.04":           "Upgrade to Ubuntu 24.04 LTS",
    "ubuntu|18.04":           "Upgrade to Ubuntu 22.04 LTS",
    "ubuntu|20.04":           "Plan upgrade to Ubuntu 24.04 LTS",
    "centos|6":               "Migrate to Rocky Linux 9 or RHEL 9",
    "centos|7":               "Migrate to Rocky Linux 9 or RHEL 9",
    "centos|8":               "Migrate to AlmaLinux 9 or RHEL 9",
    "rhel|6":                 "Upgrade to RHEL 9",
    "rhel|7":                 "Upgrade to RHEL 9",
    "rhel|8":                 "Plan upgrade to RHEL 9",
    "debian|9":               "Upgrade to Debian 12",
    "debian|10":              "Upgrade to Debian 12",
    "debian|11":              "Plan upgrade to Debian 12",
}

# ── Helper Functions ─────────────────────────────────────────
eol_cache = {}

def fetch_eol_data(product_key):
    if product_key in eol_cache:
        return eol_cache[product_key]
    try:
        r = requests.get(f"https://endoflife.date/api/{product_key}.json", timeout=10)
        if r.status_code == 200:
            eol_cache[product_key] = r.json()
            return eol_cache[product_key]
    except:
        pass
    return None

def find_cycle(eol_data, version):
    v = str(version).strip().lower()
    for c in eol_data:
        cv = str(c.get("cycle", "")).strip().lower()
        if cv == v or v in cv or cv in v:
            return c
    return None

def get_eol_status(eol_date_str):
    if not eol_date_str or str(eol_date_str) == "True":
        return "EOL", None
    if str(eol_date_str) == "False":
        return "Active", None
    try:
        eol_dt = datetime.strptime(str(eol_date_str), "%Y-%m-%d").date()
        today  = date.today()
        if eol_dt < today:
            return "EOL", (today - eol_dt).days
        return "Active", (eol_dt - today).days
    except:
        return "Unknown", None

def get_risk_level(status, days):
    if status == "EOL":
        if days and days > 730:  return "CRITICAL"
        elif days and days > 180: return "HIGH"
        return "MEDIUM"
    elif status == "Active":
        if days and days < 180: return "LOW"
        return "NONE"
    return "UNKNOWN"

def get_recommendation(os_name, version, status, days):
    key     = f"{os_name.strip().lower()}|{str(version).strip().lower()}"
    upgrade = UPGRADE_MAP.get(key, "Upgrade to latest supported version")
    if status == "EOL":
        return upgrade
    elif status == "Active":
        if days and days < 180:
            return f"EOL approaching in {days} days — {upgrade}"
        return "No action needed"
    return "Upgrade to latest supported version"

def process_csv(df):
    results  = []
    today_str = date.today().strftime("%Y-%m-%d")
    for _, row in df.iterrows():
        hostname   = row.get("Hostname",    "N/A")
        ip         = row.get("IP_Address",  "N/A")
        os_family  = str(row.get("OS_Family",  "")).strip()
        os_name    = str(row.get("OS_Name",    "")).strip()
        os_version = str(row.get("OS_Version", "")).strip()
        role       = row.get("Server_Role", "N/A")

        product_key     = OS_MAP.get(os_name.lower(), None)
        eol_status      = "Unknown"
        eol_date_result = "N/A"
        days_info       = None
        recommendation  = "Upgrade to latest supported version"
        risk_level      = "UNKNOWN"

        if product_key:
            eol_data = fetch_eol_data(product_key)
            if eol_data:
                cycle = find_cycle(eol_data, os_version)
                if cycle:
                    raw_eol               = cycle.get("eol", None)
                    eol_status, days_info = get_eol_status(raw_eol)
                    eol_date_result       = str(raw_eol) if raw_eol else "N/A"
                    recommendation        = get_recommendation(os_name, os_version, eol_status, days_info)
                    risk_level            = get_risk_level(eol_status, days_info)
                else:
                    eol_status    = "Version Not Found"
                    risk_level    = "UNKNOWN"
            else:
                eol_status = "API Error"
        else:
            eol_status = "OS Not Mapped"

        results.append({
            "Hostname":       hostname,
            "IP Address":     ip,
            "OS Family":      os_family,
            "OS Name":        os_name,
            "OS Version":     os_version,
            "Server Role":    role,
            "EOL Status":     eol_status,
            "EOL Date":       eol_date_result,
            "Risk Level":     risk_level,
            "Recommendation": recommendation,
            "Checked On":     today_str,
        })
    return pd.DataFrame(results)

# ── PDF Generator ────────────────────────────────────────────
def generate_pdf(report_df, chart_buf):
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4,
        rightMargin=2*cm, leftMargin=2*cm,
        topMargin=2*cm,   bottomMargin=2*cm)

    BANK_BLUE  = colors.HexColor("#1B3A6B")
    BANK_GOLD  = colors.HexColor("#C9A84C")
    LIGHT_GREY = colors.HexColor("#F5F5F5")
    MID_GREY   = colors.HexColor("#CCCCCC")

    style_title   = ParagraphStyle("T",  fontSize=16, fontName="Helvetica-Bold",
                                    textColor=colors.white, alignment=TA_CENTER)
    style_subtitle= ParagraphStyle("S",  fontSize=10, fontName="Helvetica",
                                    textColor=colors.white, alignment=TA_CENTER)
    style_section = ParagraphStyle("H",  fontSize=13, fontName="Helvetica-Bold",
                                    textColor=BANK_BLUE, spaceBefore=14, spaceAfter=6)
    style_body    = ParagraphStyle("B",  fontSize=9,  fontName="Helvetica",
                                    textColor=colors.HexColor("#333333"), spaceAfter=4, leading=14)
    style_footer  = ParagraphStyle("F",  fontSize=8,  fontName="Helvetica",
                                    textColor=colors.grey, alignment=TA_CENTER)
    cell_style    = ParagraphStyle("C",  fontSize=6.5,fontName="Helvetica", leading=9)
    rec_style     = ParagraphStyle("R",  fontSize=6.5,fontName="Helvetica", leading=9)

    RISK_COLORS = {
        "CRITICAL": colors.HexColor("#C0392B"),
        "HIGH":     colors.HexColor("#E67E22"),
        "MEDIUM":   colors.HexColor("#F39C12"),
        "LOW":      colors.HexColor("#27AE60"),
        "NONE":     colors.HexColor("#27AE60"),
        "UNKNOWN":  colors.grey,
    }

    story = []
    total         = len(report_df)
    eol_count     = len(report_df[report_df["EOL Status"] == "EOL"])
    active_count  = len(report_df[report_df["EOL Status"] == "Active"])
    critical_count= len(report_df[report_df["Risk Level"] == "CRITICAL"])
    high_count    = len(report_df[report_df["Risk Level"] == "HIGH"])
    unknown_count = total - eol_count - active_count

    # Header
    ht = Table([[Paragraph("BANK SERVER EOL / EOS STATUS REPORT", style_title)]], colWidths=[17*cm])
    ht.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),BANK_BLUE),
        ("TOPPADDING",(0,0),(-1,-1),20),("BOTTOMPADDING",(0,0),(-1,-1),20)]))
    story.append(ht)

    st2 = Table([[Paragraph(
        f"IT Infrastructure — End of Life Assessment &nbsp;|&nbsp; Report Date: {date.today().strftime('%B %d, %Y')}",
        style_subtitle)]], colWidths=[17*cm])
    st2.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),BANK_GOLD),
        ("TOPPADDING",(0,0),(-1,-1),6),("BOTTOMPADDING",(0,0),(-1,-1),6)]))
    story.append(st2)
    story.append(Spacer(1, 0.4*cm))

    # Confidential
    cn = Table([[Paragraph("⚠️ CONFIDENTIAL — For Internal Use Only.",
        ParagraphStyle("N", fontSize=8, fontName="Helvetica-Oblique",
        textColor=colors.HexColor("#7B0000"), alignment=TA_CENTER))]], colWidths=[17*cm])
    cn.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),colors.HexColor("#FFF3F3")),
        ("BOX",(0,0),(-1,-1),0.5,colors.HexColor("#C0392B")),
        ("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5)]))
    story.append(cn)
    story.append(Spacer(1, 0.4*cm))

    # Executive Summary
    story.append(Paragraph("1. Executive Summary", style_section))
    story.append(HRFlowable(width="100%", thickness=1.5, color=BANK_GOLD))
    story.append(Spacer(1, 0.2*cm))
    story.append(Paragraph(f"""
        This report presents the EOL/EOS assessment of <b>{total}</b> servers within the bank's IT infrastructure,
        conducted using real-time data from <b>endoflife.date</b>.<br/><br/>
        <b><font color="#C0392B">{eol_count} servers ({round(eol_count/total*100,1)}%)</font></b> have reached EOL status.
        <b><font color="#27AE60">{active_count} servers ({round(active_count/total*100,1)}%)</font></b> are actively supported.
    """, style_body))
    story.append(Spacer(1, 0.3*cm))

    # KPI
    kpi_s = ParagraphStyle("K", alignment=TA_CENTER, fontSize=9)
    kpi = Table([[
        Paragraph(f"<b><font size=18>{total}</font></b><br/>Total Servers",    kpi_s),
        Paragraph(f"<b><font size=18 color='#C0392B'>{eol_count}</font></b><br/>EOL",        kpi_s),
        Paragraph(f"<b><font size=18 color='#27AE60'>{active_count}</font></b><br/>Active",  kpi_s),
        Paragraph(f"<b><font size=18 color='#E67E22'>{critical_count}</font></b><br/>Critical", kpi_s),
        Paragraph(f"<b><font size=18 color='#F39C12'>{high_count}</font></b><br/>High Risk", kpi_s),
    ]], colWidths=[3.4*cm]*5)
    kpi.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),LIGHT_GREY),
        ("BOX",(0,0),(-1,-1),0.5,MID_GREY),("INNERGRID",(0,0),(-1,-1),0.5,MID_GREY),
        ("TOPPADDING",(0,0),(-1,-1),10),("BOTTOMPADDING",(0,0),(-1,-1),10),
        ("ALIGN",(0,0),(-1,-1),"CENTER"),("VALIGN",(0,0),(-1,-1),"MIDDLE")]))
    story.append(kpi)
    story.append(Spacer(1, 0.5*cm))

    # Chart
    story.append(Paragraph("2. EOL Status Distribution", style_section))
    story.append(HRFlowable(width="100%", thickness=1.5, color=BANK_GOLD))
    story.append(Spacer(1, 0.2*cm))
    chart_buf.seek(0)
    ci = RLImage(chart_buf, width=10*cm, height=8*cm)
    ct = Table([[ci]], colWidths=[17*cm])
    ct.setStyle(TableStyle([("ALIGN",(0,0),(-1,-1),"CENTER")]))
    story.append(ct)
    story.append(Spacer(1, 0.4*cm))

    # OS Breakdown
    story.append(Paragraph("3. EOL Breakdown by Operating System", style_section))
    story.append(HRFlowable(width="100%", thickness=1.5, color=BANK_GOLD))
    story.append(Spacer(1, 0.2*cm))
    os_summary = report_df.groupby(["OS Name","EOL Status"]).size().unstack(fill_value=0).reset_index()
    os_data = [["OS Name","EOL","Active","Other"]]
    for _, r in os_summary.iterrows():
        os_data.append([r["OS Name"], str(r.get("EOL",0)), str(r.get("Active",0)),
            str(r.get("Version Not Found",0)+r.get("Unknown",0)+r.get("API Error",0))])
    os_tbl = Table(os_data, colWidths=[5*cm,3.5*cm,3.5*cm,5*cm])
    os_tbl.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),BANK_BLUE),
        ("TEXTCOLOR",(0,0),(-1,0),colors.white),("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),
        ("FONTSIZE",(0,0),(-1,-1),9),("ALIGN",(0,0),(-1,-1),"CENTER"),
        ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,LIGHT_GREY]),
        ("BOX",(0,0),(-1,-1),0.5,MID_GREY),("INNERGRID",(0,0),(-1,-1),0.3,MID_GREY),
        ("TOPPADDING",(0,0),(-1,-1),6),("BOTTOMPADDING",(0,0),(-1,-1),6)]))
    story.append(os_tbl)
    story.append(Spacer(1, 0.5*cm))

    # Detailed Table
    story.append(Paragraph("4. Detailed Server Assessment", style_section))
    story.append(HRFlowable(width="100%", thickness=1.5, color=BANK_GOLD))
    story.append(Spacer(1, 0.2*cm))
    tbl_data = [["Hostname","IP Address","OS Name","Version","Role","EOL Status","EOL Date","Risk Level","Recommendation"]]
    for _, row in report_df.iterrows():
        risk     = str(row["Risk Level"])
        rc       = RISK_COLORS.get(risk, colors.grey)
        hex_str  = rc.hexval() if hasattr(rc, 'hexval') else "888888"
        risk_p   = Paragraph(f'<font color="#{hex_str[2:] if hex_str.startswith("0x") else hex_str}"><b>{risk}</b></font>', cell_style)
        tbl_data.append([
            Paragraph(str(row["Hostname"]),       cell_style),
            Paragraph(str(row["IP Address"]),     cell_style),
            Paragraph(str(row["OS Name"]),        cell_style),
            Paragraph(str(row["OS Version"]),     cell_style),
            Paragraph(str(row["Server Role"]),    cell_style),
            Paragraph(str(row["EOL Status"]),     cell_style),
            Paragraph(str(row["EOL Date"]),       cell_style),
            risk_p,
            Paragraph(str(row["Recommendation"]), rec_style),
        ])
    det = Table(tbl_data, colWidths=[2.2*cm,2*cm,1.8*cm,1.2*cm,1.8*cm,1.5*cm,1.7*cm,1.8*cm,3*cm], repeatRows=1)
    det.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,0),BANK_BLUE),("TEXTCOLOR",(0,0),(-1,0),colors.white),
        ("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),("FONTSIZE",(0,0),(-1,0),8),
        ("ALIGN",(0,0),(-1,-1),"CENTER"),("VALIGN",(0,0),(-1,-1),"MIDDLE"),
        ("BOX",(0,0),(-1,-1),0.5,MID_GREY),("INNERGRID",(0,0),(-1,-1),0.3,MID_GREY),
        ("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),
        ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,LIGHT_GREY]),
    ]))
    story.append(det)
    story.append(Spacer(1, 0.5*cm))

    # Recommendations
    story.append(Paragraph("5. Key Recommendations", style_section))
    story.append(HRFlowable(width="100%", thickness=1.5, color=BANK_GOLD))
    story.append(Spacer(1, 0.2*cm))
    for pt in [
        "<b>Immediate Action (CRITICAL):</b> Servers severely past EOL pose direct security and compliance risks. Immediate upgrade or decommission planning is required.",
        "<b>Short-Term Action (HIGH):</b> Include HIGH risk servers in the next upgrade cycle within the current fiscal quarter.",
        "<b>Compliance Note:</b> Running EOL servers may violate SBP IT security guidelines and expose the bank to audit findings.",
        "<b>Change Management:</b> All upgrades should follow the bank's change management process including CAB approval and rollback plans.",
        "<b>Monitoring:</b> Servers approaching EOL should be included in forward-looking upgrade roadmaps.",
    ]:
        story.append(Paragraph(f"• &nbsp; {pt}", style_body))
        story.append(Spacer(1, 0.1*cm))

    story.append(Spacer(1, 0.5*cm))
    story.append(HRFlowable(width="100%", thickness=0.5, color=MID_GREY))
    story.append(Spacer(1, 0.2*cm))
    story.append(Paragraph(
        f"Auto-generated on {date.today().strftime('%B %d, %Y')} using endoflife.date API. Confidential — Internal Use Only.",
        style_footer))

    doc.build(story)
    buf.seek(0)
    return buf

# ── Main App ─────────────────────────────────────────────────
def main():
    if not check_password():
        return

    # Sidebar
    with st.sidebar:
        st.markdown("### 🏦 Bank EOL Checker")
        st.markdown("---")
        st.markdown("**How to use:**")
        st.markdown("1. Upload your CSV file\n2. Click **Run Check**\n3. Download PDF/Excel report")
        st.markdown("---")
        st.markdown("**Required CSV columns:**")
        st.code("Hostname\nIP_Address\nOS_Family\nOS_Name\nOS_Version\nServer_Role")
        st.markdown("---")
        if st.button("🚪 Logout"):
            st.session_state.authenticated = False
            st.rerun()

    # Header
    st.markdown("""
        <div style='background:#1B3A6B; padding:24px; border-radius:8px; margin-bottom:20px'>
            <h1 style='color:white; text-align:center; margin:0; font-size:1.8rem'>
                🏦 Bank Server EOL / EOS Checker
            </h1>
            <p style='color:#C9A84C; text-align:center; margin:6px 0 0 0; font-size:0.95rem'>
                IT Infrastructure — End of Life Assessment Portal
            </p>
        </div>
    """, unsafe_allow_html=True)

    st.warning("⚠️ CONFIDENTIAL — For Internal Use Only. Authorized Personnel Only.")

    # Upload
    uploaded_file = st.file_uploader("📂 Upload Server Inventory CSV", type=["csv"])

    if uploaded_file:
        df = pd.read_csv(uploaded_file)
        st.success(f"✅ File uploaded — {len(df)} servers found")

        with st.expander("👀 Preview Uploaded Data"):
            st.dataframe(df, use_container_width=True)

        if st.button("🔍 Run EOL Check", type="primary", use_container_width=True):
            with st.spinner("Checking EOL status for all servers..."):
                report_df = process_csv(df)

            st.success("✅ EOL Check Complete!")
            st.markdown("---")

            # KPI Cards
            total          = len(report_df)
            eol_count      = len(report_df[report_df["EOL Status"] == "EOL"])
            active_count   = len(report_df[report_df["EOL Status"] == "Active"])
            critical_count = len(report_df[report_df["Risk Level"] == "CRITICAL"])
            high_count     = len(report_df[report_df["Risk Level"] == "HIGH"])

            c1, c2, c3, c4, c5 = st.columns(5)
            c1.metric("Total Servers",  total)
            c2.metric("🔴 EOL",         eol_count)
            c3.metric("🟢 Active",      active_count)
            c4.metric("🚨 Critical",    critical_count)
            c5.metric("⚠️ High Risk",   high_count)

            st.markdown("---")

            # Chart
            col1, col2 = st.columns([1, 1])
            with col1:
                st.markdown("#### EOL Status Distribution")
                fig, ax = plt.subplots(figsize=(5, 4))
                unknown_count = total - eol_count - active_count
                sizes   = [eol_count, active_count, unknown_count]
                labels  = [f'EOL ({eol_count})', f'Active ({active_count})', f'Other ({unknown_count})']
                clrs    = ['#C0392B', '#27AE60', '#95A5A6']
                ax.pie(sizes, labels=labels, colors=clrs, autopct='%1.1f%%',
                       startangle=140, explode=(0.05,0.05,0.05))
                ax.set_title("Server EOL Status", fontweight='bold')
                plt.tight_layout()
                st.pyplot(fig)
                chart_buf = io.BytesIO()
                fig.savefig(chart_buf, format='png', dpi=150, bbox_inches='tight')
                chart_buf.seek(0)
                plt.close()

            with col2:
                st.markdown("#### Risk Level Breakdown")
                risk_counts = report_df["Risk Level"].value_counts()
                risk_colors = {"CRITICAL":"#C0392B","HIGH":"#E67E22","MEDIUM":"#F39C12",
                               "LOW":"#27AE60","NONE":"#2ECC71","UNKNOWN":"#95A5A6"}
                fig2, ax2 = plt.subplots(figsize=(5, 4))
                bars = ax2.bar(risk_counts.index, risk_counts.values,
                               color=[risk_colors.get(r,"#95A5A6") for r in risk_counts.index])
                ax2.set_title("Risk Level Distribution", fontweight='bold')
                ax2.set_ylabel("Server Count")
                for bar, val in zip(bars, risk_counts.values):
                    ax2.text(bar.get_x()+bar.get_width()/2, bar.get_height()+0.3,
                             str(val), ha='center', fontweight='bold')
                plt.tight_layout()
                st.pyplot(fig2)
                plt.close()

            st.markdown("---")

            # Filter
            st.markdown("#### 📋 Detailed Server Report")
            col_f1, col_f2 = st.columns(2)
            with col_f1:
                status_filter = st.multiselect("Filter by EOL Status",
                    options=report_df["EOL Status"].unique().tolist(),
                    default=report_df["EOL Status"].unique().tolist())
            with col_f2:
                risk_filter = st.multiselect("Filter by Risk Level",
                    options=report_df["Risk Level"].unique().tolist(),
                    default=report_df["Risk Level"].unique().tolist())

            filtered_df = report_df[
                (report_df["EOL Status"].isin(status_filter)) &
                (report_df["Risk Level"].isin(risk_filter))
            ]

            def highlight_risk(val):
                colors_map = {
                    "CRITICAL": "background-color:#FFCCCC; color:#C0392B; font-weight:bold",
                    "HIGH":     "background-color:#FFE5CC; color:#E67E22; font-weight:bold",
                    "MEDIUM":   "background-color:#FFF9CC; color:#F39C12; font-weight:bold",
                    "LOW":      "background-color:#CCFFCC; color:#27AE60; font-weight:bold",
                    "NONE":     "background-color:#CCFFCC; color:#27AE60",
                }
                return colors_map.get(val, "")

            styled = filtered_df.style.applymap(highlight_risk, subset=["Risk Level"])
            st.dataframe(styled, use_container_width=True, height=400)

            st.markdown("---")

            # Downloads
            st.markdown("#### 📥 Download Reports")
            dl1, dl2 = st.columns(2)

            with dl1:
                pdf_buf = generate_pdf(report_df, chart_buf)
                st.download_button(
                    label="📄 Download PDF Report",
                    data=pdf_buf,
                    file_name=f"EOL_Report_{date.today().strftime('%Y%m%d')}.pdf",
                    mime="application/pdf",
                    use_container_width=True
                )

            with dl2:
                excel_buf = io.BytesIO()
                with pd.ExcelWriter(excel_buf, engine="openpyxl") as writer:
                    report_df.to_excel(writer, index=False, sheet_name="EOL Report")
                excel_buf.seek(0)
                st.download_button(
                    label="📊 Download Excel Report",
                    data=excel_buf,
                    file_name=f"EOL_Report_{date.today().strftime('%Y%m%d')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True
                )

if __name__ == "__main__":
    main()
