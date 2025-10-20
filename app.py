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


def db_list_by_type():
    # Hent en databaseforbindelse
    db = get_db()
    
    # Udfør SQL-forespørgsel for at hente monsterdata
    # Vi henter MonsterID, navn, størrelse, type og attributnavn og relation
    # LEFT JOIN sikrer, at vi får alle monstre, selvom de ikke har attributter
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
    
    # Hent alle rækker som en liste af dicts
    rows = cur.fetchall()

    # Opret en OrderedDict for at bevare rækkefølgen af typer
    grouped = OrderedDict()
    
    # Loop igennem hver række fra forespørgslen
    for row in rows:
        # Hvis monsterets type ikke er sat, brug "Unknown"
        t = row["Type"] or "Unknown"
        
        # Hvis typen ikke findes i dicten, opret en tom liste
        if t not in grouped:
            grouped[t] = []

        # Tjek om vi allerede har tilføjet dette monster
        # Vi sammenligner med sidste monster i listen for denne type
        if not grouped[t] or grouped[t][-1]["MonsterID"] != row["MonsterID"]:
            monster = {
                "MonsterID": row["MonsterID"],
                "Name": row["MonsterName"],
                "Size": row["Size"],
                "Type": row["Type"],
                "Attributes": []  # Start med tom liste af attributter
            }
            # Tilføj monsteret til listen under type
            grouped[t].append(monster)
        else:
            # Hvis monsteret allerede er i listen så hent det eksisterende objekt
            monster = grouped[t][-1]

        # Hvis rækken har en attribut så tilføj den til monsterets attributliste
        if row["AttrName"] is not None:
            monster["Attributes"].append({
                "Name": row["AttrName"],
                "Relation": row["Relation"]
            })

    # Returner dict med typer som keys og lister af monstre som values
    return grouped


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




# denne del er der udnyttet ai for at få til at virke ordenligt siden jeg har gjort der svært for mig selv
# med flere tabeller i min db

def db_search(search_term):
    # Hent en databaseforbindelse
    db = get_db()

    # 1 forespørgsel: søg efter monstre med navn der matcher search_term
    #  vi bruger '%' omkring søgetermen for at lave en "contains"-søgning så man ikke behøver at skrive hele navnet
    cur = db.execute("""
        SELECT MonsterID, Name, Size, Type
        FROM Monsters
        WHERE Name LIKE ?
        ORDER BY Name
    """, ('%' + search_term + '%',))
    
    # Gem resultaterne som en liste af dicts
    results = [dict(row) for row in cur.fetchall()]

    # Hvis der ikke blev fundet nogen monstre via navn
    if not results:
        # 2 forespørgsel: søg efter monstre, der har attributter der matcher søgetermen
        # DISTINCT sikrer at samme monster ikke kommer flere gange
        cur = db.execute("""
            SELECT DISTINCT m.MonsterID, m.Name, m.Size, m.Type
            FROM Monsters m
            JOIN MonsterAttributes ma ON m.MonsterID = ma.MonsterID
            JOIN Attributes a ON ma.AttributeID = a.AttributeID
            WHERE a.Name LIKE ?
            ORDER BY m.Name
        """, ('%' + search_term + '%',))
        
        # Gem resultaterne som en liste af dicts
        results = [dict(row) for row in cur.fetchall()]

    # Tilføj attributter til hvert monster i resultaterne
    for m in results:
        # Hent alle attributter for monsteret
        cur = db.execute("""
            SELECT a.Name, ma.Relation
            FROM MonsterAttributes ma
            JOIN Attributes a ON ma.AttributeID = a.AttributeID
            WHERE ma.MonsterID = ?
        """, (m["MonsterID"],))
        
        # Gem attributterne som en liste af dicts under key "Attributes"
        m["Attributes"] = [dict(row) for row in cur.fetchall()]

    # Returner resultaterne pakket ind i et dict
    return {"members": results}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=True)