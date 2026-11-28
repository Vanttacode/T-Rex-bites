"""A stand-in for FieldStation42's API, for the screen tests (ci/ui-test.sh)."""
import json, os
from pathlib import Path
from fastapi import FastAPI, Request
app = FastAPI()
CONFS = Path(os.environ["FAKE_CONFS"])
def path_of(name):
    for p in CONFS.glob("*.json"):
        if p.name != "main_config.json" and json.loads(p.read_text())["station_conf"]["network_name"] == name:
            return p
@app.post("/stations")
async def create(req: Request):
    body = await req.json(); n = body["station_conf"]["network_name"]
    (CONFS / f"{n}.json").write_text(json.dumps(body)); return {"success": True}
@app.put("/stations/{name}")
async def update(name: str, req: Request):
    path_of(name).write_text(json.dumps(await req.json())); return {"success": True}
@app.delete("/stations/{name}")
async def delete(name: str):
    path_of(name).unlink(); return {"success": True}
@app.post("/build/{kind}/{a}")
@app.post("/build/{kind}/{a}/{b}")
async def build(kind: str, a: str, b: str = ""): return {"task_id": "t"}
@app.get("/build/{kind}/status/{t}")
@app.get("/build/{kind}/{x}/status/{t}")
async def bstatus(kind: str, t: str, x: str = ""): return {"status": "done", "log": ""}
@app.post("/manage/restart")
async def restart(): return {"status": "restarting"}
@app.get("/player/status")
async def status(): return {"status": "playing", "network_name": "T-Rex TV", "channel_number": 3, "title": "Dinosaurios ep1"}
@app.api_route("/player/{rest:path}", methods=["GET", "POST"])
async def player(rest: str): return {"ok": True}
