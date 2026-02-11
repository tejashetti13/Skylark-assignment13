    
import os
import requests
import pandas as pd
from datetime import datetime
from dotenv import load_dotenv
from llm_parser import parse_question

load_dotenv()

API_KEY = os.getenv("MONDAY_API_KEY")
BOARD_ID = os.getenv("DEALS_BOARD_ID")

url = "https://api.monday.com/v2"

headers = {
    "Authorization": API_KEY,
    "Content-Type": "application/json",
}


def fetch_data():
    query = f"""
    query {{
      boards(ids: {BOARD_ID}) {{
        columns {{
          id
          title
        }}
        items_page {{
          items {{
            name
            column_values {{
              id
              text
            }}
          }}
        }}
      }}
    }}
    """

    response = requests.post(url, json={"query": query}, headers=headers)
    data = response.json()

    board = data['data']['boards'][0]
    column_map = {col['id']: col['title'] for col in board['columns']}

    items = board['items_page']['items']

    rows = []
    for item in items:
        row = {"deal_name": item["name"]}
        for col in item["column_values"]:
            column_name = column_map.get(col["id"], col["id"])
            row[column_name] = col["text"]
        rows.append(row)

    df = pd.DataFrame(rows)

    # conversions
    if "Masked Deal value" in df.columns:
        df["Masked Deal value"] = pd.to_numeric(df["Masked Deal value"], errors="coerce")

    if "Tentative Close Date" in df.columns:
        df["Tentative Close Date"] = pd.to_datetime(
            df["Tentative Close Date"], errors="coerce"
        )

    if "Sector/service" in df.columns:
        df["Sector/service"] = df["Sector/service"].str.strip().str.title()

    return df


def answer_question(question):
    df = fetch_data()

    sectors = df["Sector/service"].dropna().unique()
    parsed = parse_question(question, sectors)

    parsed = parse_question(question, sectors)

    sector = parsed.get("sector")

    # if LLM failed → fallback to keyword search
    if not sector:
        for s in sectors:
            if s.lower() in question.lower():
                sector = s
                break

    # still nothing
    if not sector:
        return "I could not detect the sector from the question."


    today = datetime.today()
    current_quarter = (today.month - 1) // 3 + 1
    current_year = today.year

    sector_df = df[df["Sector/service"] == sector]

    quarter_df = sector_df[
        (sector_df["Tentative Close Date"].dt.year == current_year) &
        ((sector_df["Tentative Close Date"].dt.month - 1) // 3 + 1 == current_quarter)
    ]

    total_pipeline = quarter_df["Masked Deal value"].sum()
    deal_count = len(quarter_df)

    if deal_count == 0:
        return f"No active {sector} deals closing this quarter."

    avg = total_pipeline / deal_count

    # ======================
    # stage info
    # ======================
    stage_counts = quarter_df["Deal Stage"].value_counts()

    # ======================
    # top deals
    # ======================
    top_deals = quarter_df.sort_values(
        by="Masked Deal value", ascending=False
    ).head(3)

    # ======================
    # insight logic
    # ======================
    early_stage = stage_counts.get("B. Sales Qualified Leads", 0)
    negotiation = stage_counts.get("F. Negotiations", 0)

    if early_stage > negotiation:
        insight = "Majority of deals are early stage → conversion risk exists."
    else:
        insight = "Good number of deals in advanced stages → healthy pipeline."

    # ======================
    # build answer
    # ======================
    answer = f"""
    Pipeline Summary for {sector} (Q{current_quarter}):

    Total Deals: {deal_count}
    Total Value: {total_pipeline:,.0f}
    Average Deal Size: {avg:,.0f}

    Stage Breakdown:
    {stage_counts.to_string()}

    Top Deals to Focus:
    """

    for _, row in top_deals.iterrows():
        answer += f"\n- {row['deal_name']} | {row['Masked Deal value']:,.0f} | {row['Owner code']}"

    answer += f"\n\nInsight:\n{insight}"

    return answer


