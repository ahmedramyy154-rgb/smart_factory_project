import os
import pandas as pd
from datetime import datetime

DECISIONS = []

def log_decision(table, issue, rows_affected, action, reason):
    DECISIONS.append({
        "time": datetime.now().isoformat(timespec="seconds"),
        "table": table,
        "issue": issue,
        "rows_affected": int(rows_affected),
        "action": action,
        "reason": reason,
    })

def save_decisions(path="../logs/decision_log_bi.csv", append=True):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    new_df = pd.DataFrame(DECISIONS)
    if append and os.path.exists(path):
        old_df = pd.read_csv(path)
        tables_new = set(new_df["table"].unique()) if not new_df.empty else set()
        old_df = old_df[~old_df["table"].isin(tables_new)]
        combined = pd.concat([old_df, new_df], ignore_index=True)
        combined.to_csv(path, index=False)
    else:
        new_df.to_csv(path, index=False)
