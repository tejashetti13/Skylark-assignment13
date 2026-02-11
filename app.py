import os
import requests
import pandas as pd
from dotenv import load_dotenv

# ======================================================
# LOAD ENV
# ======================================================
load_dotenv()

API_KEY = os.getenv("MONDAY_API_KEY")
BOARD_ID = os.getenv("DEALS_BOARD_ID")

# ======================================================
# API DETAILS
# ======================================================
url = "https://api.monday.com/v2"

headers = {
    "Authorization": API_KEY,
    "Content-Type": "application/json",
}

# ======================================================
# QUERY (fetch columns + items)
# ======================================================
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

# ======================================================
# CALL API
# ======================================================
response = requests.post(url, json={"query": query}, headers=headers)
data = response.json()

# ======================================================
# EXTRACT BOARD
# ======================================================
board = data['data']['boards'][0]

# ======================================================
# MAP COLUMN ID → TITLE
# ======================================================
column_map = {col['id']: col['title'] for col in board['columns']}

# ======================================================
# BUILD ROWS
# ======================================================
items = board['items_page']['items']
rows = []

for item in items:
    row = {"deal_name": item["name"]}

    for col in item["column_values"]:
        column_name = column_map.get(col["id"], col["id"])
        row[column_name] = col["text"]

    rows.append(row)

# ======================================================
# CREATE DATAFRAME
# ======================================================
df = pd.DataFrame(rows)

print("\nRAW DATA:\n")
print(df.head())

# ======================================================
# TYPE CONVERSIONS
# ======================================================

# money
if "Masked Deal value" in df.columns:
    df["Masked Deal value"] = pd.to_numeric(
        df["Masked Deal value"], errors="coerce"
    )

# probability
if "Closure Probability" in df.columns:
    df["Closure Probability"] = pd.to_numeric(
        df["Closure Probability"], errors="coerce"
    )

# dates
if "Tentative Close Date" in df.columns:
    df["Tentative Close Date"] = pd.to_datetime(
        df["Tentative Close Date"], errors="coerce"
    )

if "Close Date (A)" in df.columns:
    df["Close Date (A)"] = pd.to_datetime(
        df["Close Date (A)"], errors="coerce"
    )

if "Created Date" in df.columns:
    df["Created Date"] = pd.to_datetime(
        df["Created Date"], errors="coerce"
    )

# clean sector
if "Sector/service" in df.columns:
    df["Sector/service"] = df["Sector/service"].str.strip().str.title()

from datetime import datetime

today = datetime.today()

current_quarter = (today.month - 1) // 3 + 1
current_year = today.year

print("Current quarter:", current_quarter)

# ======================================================
# SHOW FINAL RESULT
# ======================================================
print("\nCLEANED DATA:\n")
print(df.head())

print("\nDATA TYPES:\n")
print(df.dtypes)
# ======================================================
# SIMPLE CONVERSATIONAL INPUT
# ======================================================

from datetime import datetime

question = input("\nAsk your business question: ").lower()

today = datetime.today()
current_quarter = (today.month - 1) // 3 + 1
current_year = today.year


# ======================================================
# DETECT SECTOR FROM QUESTION
# ======================================================

available_sectors = df["Sector/service"].dropna().unique()

sector_found = None

for s in available_sectors:
    if s.lower() in question:
        sector_found = s
        break


# if sector not found
if sector_found is None:
    print("\nI could not detect the sector in your question.")
    print("Available sectors:", list(available_sectors))
    exit()


# ======================================================
# FILTER
# ======================================================

sector_df = df[df["Sector/service"] == sector_found]

quarter_df = sector_df[
    (sector_df["Tentative Close Date"].dt.year == current_year) &
    ((sector_df["Tentative Close Date"].dt.month - 1) // 3 + 1 == current_quarter)
]
stage_counts = quarter_df["Deal Stage"].value_counts()
total_pipeline = quarter_df["Masked Deal value"].sum()
deal_count = len(quarter_df)


# ======================================================
# ANSWER
# ======================================================

if deal_count == 0:
    print(f"\nNo active {sector_found} deals closing this quarter.")
else:
    avg = total_pipeline / deal_count
    early_stage = stage_counts.get("B. Sales Qualified Leads", 0)
    negotiation = stage_counts.get("F. Negotiations", 0)

    print(f"""
Pipeline Summary for {sector_found} (Q{current_quarter}):

• Total Deals: {deal_count}
• Total Value: {total_pipeline:,.0f}
• Average Deal Size: {avg:,.0f}

Stage Breakdown:
{stage_counts.to_string()}

Insight:
""")

    if early_stage > negotiation:
        print("Majority of deals are still early in the funnel → conversion risk exists.")
    else:
        print("Strong number of deals in advanced stages → closure outlook positive.")

    print("\nNote: Based on tentative close dates.")
# ======================================================
# TOP DEALS
# ======================================================

top_deals = quarter_df.sort_values(
    by="Masked Deal value", ascending=False
).head(3)

print("\nTop Deals to Focus:\n")

for _, row in top_deals.iterrows():
    print(
        f"- {row['deal_name']} | {row['Masked Deal value']:,.0f} | "
        f"{row['Deal Stage']} | Owner: {row['Owner code']}"
    )
# ======================================================
# DATA QUALITY CHECK
# ======================================================

missing_value = quarter_df["Masked Deal value"].isna().sum()
missing_date = quarter_df["Tentative Close Date"].isna().sum()
missing_prob = quarter_df["Closure Probability"].isna().sum()

print("\nData Quality Notes:\n")

if missing_value > 0:
    print(f"- {missing_value} deals missing value information.")
if missing_date > 0:
    print(f"- {missing_date} deals missing tentative close date.")
if missing_prob > 0:
    print(f"- {missing_prob} deals missing probability.")

if missing_value == 0 and missing_date == 0 and missing_prob == 0:
    print("- Data completeness looks good.")


