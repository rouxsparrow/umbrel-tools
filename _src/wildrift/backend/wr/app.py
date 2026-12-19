"""Wild Rift companion: API + static files + scheduled crawls.

    uvicorn wr.app:app --host 0.0.0.0 --port 8790

Env: WR_DATA_DIR (data dir), WR_SCHEDULER=0 (no crawls), WR_TZ, WR_NIGHTLY_HOUR.
"""
import hashlib
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from wr import jobs
from wr.db import connect, get_doc, get_kv
from wr.paths import ROOT

DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
_V = Path(__file__).resolve().parents[2] / "VERSION"
VERSION = _V.read_text().strip() if _V.exists() else "dev"


@asynccontextmanager
async def lifespan(app):
    sched = jobs.start_scheduler() if os.environ.get("WR_SCHEDULER", "1") != "0" else None
    app.state.sched = sched
    yield
    if sched:
        sched.shutdown(wait=False)


app = FastAPI(title="Wild Rift companion", lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json")
app.add_middleware(GZipMiddleware, minimum_size=1024)


@app.get("/api/version")
def version():
    return {"version": VERSION}


@app.get("/api/bootstrap")
def bootstrap(request: Request):
    with connect() as con:
        r = con.execute("SELECT value FROM kv WHERE key='bootstrap'").fetchone()
    if not r:
        raise HTTPException(503, "no data yet: the first crawl has not finished")
    etag = '"%s"' % hashlib.md5(r["value"].encode()).hexdigest()[:16]
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304)
    return Response(r["value"], media_type="application/json", headers={"ETag": etag, "Cache-Control": "no-cache"})


@app.get("/api/items/{slug}")
def item(slug: str):
    d = get_doc("item", slug)
    if not d:
        raise HTTPException(404, "no such item")
    return d


@app.get("/api/champions/{slug}")
def champion(slug: str):
    d = get_doc("champion", slug)
    if not d:
        raise HTTPException(404, "no such champion")
    with connect() as con:
        d["trend"] = [dict(r) for r in con.execute(
            "SELECT day, bracket, lane, rank, tier, wr, pick, ban FROM tx_stats WHERE slug=? ORDER BY day DESC LIMIT 600",
            (slug,))]
    return d


@app.get("/api/status")
def status():
    sched = app.state.sched
    with connect() as con:
        runs = [dict(r) for r in con.execute("SELECT * FROM runs ORDER BY id DESC LIMIT 30")]
    files = {}
    for name in ("rpn_items.json", "rpn_champions.json", "wl_champions.json", "china_top.json", "tencent.json",
                 "wl_videos.json"):
        p = ROOT / "data" / name
        if p.exists():
            files[name] = p.stat().st_mtime
    return {
        "running": jobs.current(),
        "runs": runs,
        "next": {j.id: j.next_run_time.isoformat() for j in sched.get_jobs()} if sched else {},
        "patchCheck": get_kv("patch_check"), "itemsPatch": get_kv("items_patch"),
        "files": files, "meta": (get_kv("bootstrap") or {}).get("meta"),
        "jobs": [j for j in jobs.JOBS if j != "restore"], "tz": jobs.TZ,
    }


@app.post("/api/jobs/{job}")
def run(job: str):
    ok, msg = jobs.start_job(job, "manual")
    return JSONResponse({"ok": ok, "message": msg}, status_code=202 if ok else 409)


@app.get("/api/archive")
def archive_list():
    from wr import archive
    from wr.db import get_kv
    return {"archives": archive.listing(), "keep": archive.KEEP, "guard": get_kv("guard")}


@app.post("/api/archive/{name}/restore")
def archive_restore(name: str):
    ok, msg = jobs.start_restore(name)
    if not ok:
        raise HTTPException(409, msg)
    return {"ok": True, "message": msg}


@app.get("/api/runs/{run_id}/log")
def run_log(run_id: int):
    with connect() as con:
        r = con.execute("SELECT log FROM runs WHERE id=?", (run_id,)).fetchone()
    p = jobs.LOGS / (r["log"] if r else "")
    if not r or not p.is_file():
        raise HTTPException(404, "no log")
    return Response(p.read_text(encoding="utf-8", errors="replace")[-200_000:], media_type="text/plain; charset=utf-8")


class CachedStatic(StaticFiles):
    """Icons, splash and videos never change under the same name: let browsers keep them a week."""

    async def get_response(self, path, scope):
        resp = await super().get_response(path, scope)
        if resp.status_code == 200:
            resp.headers["Cache-Control"] = "public, max-age=604800"
        return resp


for sub in ("icons", "splash", "videos"):
    (ROOT / sub).mkdir(parents=True, exist_ok=True)
    app.mount(f"/{sub}", CachedStatic(directory=ROOT / sub), name=sub)

if (DIST / "assets").exists():
    app.mount("/assets", CachedStatic(directory=DIST / "assets"), name="assets")


@app.get("/{path:path}", include_in_schema=False)
def spa(path: str):
    """The Vue app: real files from dist/, every other path gets index.html (client-side routes)."""
    if path.startswith("api/"):
        raise HTTPException(404)
    f = (DIST / path).resolve()
    if path and f.is_file() and DIST.resolve() in f.parents:
        return FileResponse(f)
    index = DIST / "index.html"
    if not index.exists():
        return JSONResponse({"error": "frontend not built: cd frontend && npm run build"}, status_code=503)
    return FileResponse(index, headers={"Cache-Control": "no-cache"})
