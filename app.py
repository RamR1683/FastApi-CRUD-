import os
from io import BytesIO
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from openpyxl import Workbook
from pydantic import BaseModel, ConfigDict, Field

# In-memory jumonji by default. Set MONGODB_URI (and add pymongo to requirements.txt) to keep data.
URI = os.getenv("MONGODB_URI")
if URI:
    from pymongo import MongoClient
    from pymongo.errors import DuplicateKeyError
else:
    from jumonji import MongoClient
    from jumonji.errors import DuplicateKeyError

client = MongoClient(URI) if URI else MongoClient()
db = client["crud"]
users, teams = db["users"], db["teams"]
users.create_index("key", unique=True)  # blocks duplicate name + country


def make_key(name, country):
    return f"{name.lower()}|{country.lower()}"


def seed():
    """Safe to run many times: $setOnInsert never creates a second copy."""
    for i, team in enumerate(["Alpha", "Bravo", "Charlie", "Delta", "Echo"], 1):
        teams.update_one({"_id": i}, {"$setOnInsert": {"TeamName": team}}, upsert=True)
    if users.count_documents({}):
        return
    first = ["Arun", "Priya", "John", "Emma", "Kenji", "Sofia", "Omar", "Lucas", "Mei", "Fatima"]
    last = ["Kumar", "Smith", "Tanaka", "Garcia", "Khan"]
    places = [("Asia", "India"), ("Asia", "Japan"), ("Asia", "Singapore"),
              ("Europe", "Germany"), ("Europe", "France"), ("North America", "USA"),
              ("North America", "Canada"), ("South America", "Brazil"),
              ("Africa", "Kenya"), ("Oceania", "Australia")]
    for n in range(50):
        name = f"{first[n % 10]} {last[n // 10]}"
        region, country = places[(n * 3) % 10]
        doc = {"name": name, "region": region, "country": country,
               "teamid": n % 5 + 1, "key": make_key(name, country)}
        users.update_one({"_id": n + 1}, {"$setOnInsert": doc}, upsert=True)


seed()
app = FastAPI(title="User CRUD")


class UserIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=80)
    region: str = Field(min_length=1, max_length=50)
    country: str = Field(min_length=1, max_length=50)
    teamid: int


def out(doc):
    return {"id": doc["_id"], **{k: doc[k] for k in ("name", "region", "country", "teamid")}}


def prepare(user: UserIn, user_id=None):
    if not teams.find_one({"_id": user.teamid}):
        raise HTTPException(400, "That team does not exist")
    data = {**user.model_dump(), "key": make_key(user.name, user.country)}
    other = users.find_one({"key": data["key"]})
    if other and other["_id"] != user_id:
        raise HTTPException(409, "A user with this name and country already exists")
    return data


@app.get("/")
def home():
    return FileResponse(Path(__file__).parent / "index.html")


@app.get("/api/db")
def view_database():
    """Raw documents, read straight from the database."""
    return {"storage": "MongoDB" if URI else "jumonji (in memory)",
            "total_users": users.count_documents({}),
            "users": list(users.find().sort("_id", -1))}


@app.get("/api/export")
def export_excel():
    book = Workbook()
    sheet = book.active
    sheet.title = "Users"
    sheet.append(["Id", "Name", "Region", "Country", "Teamid"])
    for u in list_users():
        sheet.append(list(u.values()))
        for c in sheet[sheet.max_row]:
            if isinstance(c.value, str):
                c.data_type = "s"  # typed text is never run as a formula
    other = book.create_sheet("Teams")
    other.append(["Teamid", "TeamName"])
    for t in list_teams():
        other.append([t["teamid"], t["TeamName"]])
    for ws in book:
        ws.freeze_panes = "A2"
        for col in "ABCDE"[:ws.max_column]:
            ws.column_dimensions[col].width = 20
    buf = BytesIO()
    book.save(buf)
    return Response(buf.getvalue(),
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="users.xlsx"'})


@app.get("/api/teams")
def list_teams():
    return [{"teamid": t["_id"], "TeamName": t["TeamName"]} for t in teams.find().sort("_id", 1)]


@app.get("/api/users")
def list_users():
    return [out(u) for u in users.find().sort("_id", 1)]


@app.get("/api/users/{user_id}")
def get_user(user_id: int):
    doc = users.find_one({"_id": user_id})
    if not doc:
        raise HTTPException(404, "User not found")
    return out(doc)


@app.post("/api/users", status_code=201)
def create_user(user: UserIn):
    data = prepare(user)
    for _ in range(5):  # retry if two requests pick the same id
        last = list(users.find().sort("_id", -1).limit(1))
        doc = {"_id": last[0]["_id"] + 1 if last else 1, **data}
        try:
            users.insert_one(doc)
            print("STORED:", users.find_one({"_id": doc["_id"]}), flush=True)
            return out(doc)
        except DuplicateKeyError:
            prepare(user)
    raise HTTPException(409, "Could not save, please try again")


@app.put("/api/users/{user_id}")
def update_user(user_id: int, user: UserIn):
    get_user(user_id)
    try:
        users.update_one({"_id": user_id}, {"$set": prepare(user, user_id)})
    except DuplicateKeyError:
        raise HTTPException(409, "A user with this name and country already exists")
    print("UPDATED:", users.find_one({"_id": user_id}), flush=True)
    return get_user(user_id)


@app.delete("/api/users/{user_id}", status_code=204)
def delete_user(user_id: int):
    if not users.delete_one({"_id": user_id}).deleted_count:
        raise HTTPException(404, "User not found")
    print("DELETED: user", user_id, flush=True)
