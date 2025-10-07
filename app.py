from flask import Flask, request, render_template, g
import sqlite3
from collections import OrderedDict

app = Flask(__name__)
DB_MHW = "./db/MHW.db"

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_MHW)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(exception):
    db = g.pop("db", None)
    if db is not None:
        db.close()

# NEW helper: fetch all monsters and attributes, grouped by Type
def db_list_by_type():
    db = get_db()
    cur = db.execute("""
        SELECT
            m.MonsterID,
            m.Name AS MonsterName,
            m.Size,
            m.Type,
            a.Name AS AttrName,
            ma.Relation
        FROM Monsters m
        LEFT JOIN MonsterAttributes ma ON m.MonsterID = ma.MonsterID
        LEFT JOIN Attributes a ON ma.AttributeID = a.AttributeID
        ORDER BY m.Type, m.Name, a.Name
    """)
    rows = cur.fetchall()

    grouped = OrderedDict()
    # We'll iterate rows, creating monster entries as necessary
    for row in rows:
        t = row["Type"] or "Unknown"
        if t not in grouped:
            grouped[t] = []

        # if this monster is new for this type, append a new dict
        if not grouped[t] or grouped[t][-1]["MonsterID"] != row["MonsterID"]:
            monster = {
                "MonsterID": row["MonsterID"],
                "Name": row["MonsterName"],
                "Size": row["Size"],
                "Type": row["Type"],
                "Attributes": []
            }
            grouped[t].append(monster)
        else:
            monster = grouped[t][-1]

        # add attribute if present
        if row["AttrName"] is not None:
            monster["Attributes"].append({
                "Name": row["AttrName"],
                "Relation": row["Relation"]
            })

    return grouped  # OrderedDict: Type -> [monster, monster, ...]

# NEW route for /list
@app.route("/list", methods=["GET"])
def list_page():
    types = db_list_by_type()
    # pass the OrderedDict to the template; iterate with .items() in jinja
    return render_template("list.html", title="Monsters by Type", types=types)

# Homepage route
@app.route("/", methods=["GET"])
def home_page():
    return render_template("main.html", title="Welcome to Monster Hunter DB")

# Search route (unchanged)
@app.route("/search", methods=["GET", "POST"])
def search_page():
    members = {"members": []}
    if request.method == "POST":
        search_term = request.form.get("search_term", "").strip()
        if search_term:
            members = db_search(search_term)
    return render_template("search.html", title="Monster Search", members=members)

def db_search(search_term):
    db = get_db()

    cur = db.execute("""
        SELECT MonsterID, Name, Size, Type
        FROM Monsters
        WHERE Name LIKE ?
        ORDER BY Name
    """, ('%' + search_term + '%',))
    results = [dict(row) for row in cur.fetchall()]

    if not results:
        cur = db.execute("""
            SELECT DISTINCT m.MonsterID, m.Name, m.Size, m.Type
            FROM Monsters m
            JOIN MonsterAttributes ma ON m.MonsterID = ma.MonsterID
            JOIN Attributes a ON ma.AttributeID = a.AttributeID
            WHERE a.Name LIKE ?
            ORDER BY m.Name
        """, ('%' + search_term + '%',))
        results = [dict(row) for row in cur.fetchall()]

    for m in results:
        cur = db.execute("""
            SELECT a.Name, ma.Relation
            FROM MonsterAttributes ma
            JOIN Attributes a ON ma.AttributeID = a.AttributeID
            WHERE ma.MonsterID = ?
        """, (m["MonsterID"],))
        m["Attributes"] = [dict(row) for row in cur.fetchall()]

    return {"members": results}

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=True)
#f