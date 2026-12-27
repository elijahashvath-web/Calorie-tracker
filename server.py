import os, sqlite3, datetime
from fastmcp import FastMCP

DB = os.environ.get("DB_PATH", "log.db")
SECRET = os.environ.get("SECRET_PATH", "change-me")

mcp = FastMCP("Calorie Tracker", instructions=(
    "Use this to track food. Estimate the calories and macros yourself, "
    "and search the web for brand items. Then call log_food with the "
    "totals for the portion eaten. Use get_today for totals and "
    "get_history for past days."))

def db():
    c = sqlite3.connect(DB)
    c.execute("create table if not exists log (id integer primary key, day text, meal text, food text, grams real, kcal real, protein real, carbs real, fat real)")
    c.execute("create table if not exists goal (id integer primary key check (id=1), kcal real, protein real)")
    return c

def today():
    return datetime.date.today().isoformat()

@mcp.tool()
def log_food(food: str, grams: float, kcal: float, protein: float = 0, carbs: float = 0, fat: float = 0, meal: str = "snack", day: str = "") -> dict:
    """Use this to save one food to the log. kcal, protein, carbs and fat are totals for the portion eaten, not per 100 g. day is YYYY-MM-DD, blank means today."""
    c = db()
    c.execute("insert into log (day, meal, food, grams, kcal, protein, carbs, fat) values (?,?,?,?,?,?,?,?)",
        (day or today(), meal, food, grams, kcal, protein, carbs, fat))
    c.commit()
    return get_today()

@mcp.tool(annotations={"readOnlyHint": True})
def get_today(day: str = "") -> dict:
    """Use this for the running total and every entry for today, or for a given day (YYYY-MM-DD)."""
    d = day or today()
    c = db()
    rows = c.execute("select id, meal, food, grams, kcal, protein from log where day=?", (d,)).fetchall()
    g = c.execute("select kcal, protein from goal where id=1").fetchone()
    return {"day": d,
        "total_kcal": round(sum(r[4] for r in rows)),
        "total_protein_g": round(sum(r[5] for r in rows)),
        "goal_kcal": g[0] if g else None,
        "goal_protein_g": g[1] if g else None,
        "entries": [{"id": r[0], "meal": r[1], "food": r[2], "grams": r[3], "kcal": r[4]} for r in rows]}

@mcp.tool(annotations={"readOnlyHint": True})
def get_history(days: int = 7) -> list:
    """Use this for daily calorie and protein totals over the last N days."""
    since = (datetime.date.today() - datetime.timedelta(days=days - 1)).isoformat()
    rows = db().execute("select day, sum(kcal), sum(protein) from log where day>=? group by day order by day", (since,)).fetchall()
    return [{"day": r[0], "kcal": round(r[1]), "protein_g": round(r[2])} for r in rows]

@mcp.tool()
def delete_entry(entry_id: int) -> str:
    """Use this to remove a wrongly logged entry by its id from get_today."""
    c = db()
    c.execute("delete from log where id=?", (entry_id,))
    c.commit()
    return "deleted"

@mcp.tool()
def set_goal(kcal: float, protein: float = 0) -> str:
    """Use this to set the daily calorie and protein targets."""
    c = db()
    c.execute("insert or replace into goal (id, kcal, protein) values (1,?,?)", (kcal, protein))
    c.commit()
    return "goal saved"

if __name__ == "__main__":
    mcp.run(transport="http", host="0.0.0.0", port=int(os.environ.get("PORT", 8000)), path=f"/{SECRET}/mcp")
