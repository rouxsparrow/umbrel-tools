"""Crawl jobs and their schedule.

Each step runs a crawler as a subprocess (memory is freed after, a crash cannot take the server down).
A failed step does not stop the job: every crawler keeps the last good data for what it could not fetch,
and ingest runs at the end either way.

    nightly      05:00  CN builds, wildlegends guides + counters, China top, Tencent stats, wr-meta tier stats,
                        patch notes, classes, splash, new videos, ingest
    wrmeta       Sun 04:00 and on a new patch: every wr-meta champion guide (1 page/s, ~3 min), ingest
    patch-check  6 h    riftpatchnotes home page: a new patch name -> run "items"
    items        on patch / by hand: item stats, passives and patch history, patch notes, ingest
"""
import os
import re
import subprocess
import sys
import threading
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from wr.db import connect, get_kv, set_kv
from wr.paths import ROOT

BACKEND = Path(__file__).resolve().parents[1]
LOGS = ROOT / "logs"
TZ = os.environ.get("WR_TZ", "Asia/Singapore")
NIGHTLY_HOUR = int(os.environ.get("WR_NIGHTLY_HOUR", "5"))

STEPS = {
    "champions": ["wr.crawlers.champions", "--refresh"],
    "wildlegends": ["wr.crawlers.wildlegends", "--refresh"],
    "china": ["wr.crawlers.china"],
    "tencent": ["wr.crawlers.tencent"],
    "patches": ["wr.crawlers.patches"],
    "splash": ["wr.crawlers.splash"],
    "classes": ["wr.crawlers.classes"],
    "videos": ["wr.crawlers.wildlegends", "--videos", "all"],
    "items": ["wr.crawlers.riftpatchnotes", "--refresh"],
    "wrmeta-stats": ["wr.crawlers.wrmeta", "--stats-only"],
    "wrmeta": ["wr.crawlers.wrmeta", "--refresh"],
    "ingest": ["wr.ingest"],
    # first run: reuse pages already in cache/ (a first run cut off by a restart picks up where it stopped)
    "items-cached": ["wr.crawlers.riftpatchnotes"],
    "champions-cached": ["wr.crawlers.champions"],
    "wildlegends-cached": ["wr.crawlers.wildlegends"],
    "wrmeta-cached": ["wr.crawlers.wrmeta"],
}
JOBS = {
    "nightly": ["champions", "wildlegends", "china", "tencent", "patches", "wrmeta-stats", "classes", "splash", "videos", "ingest"],
    "items": ["items", "patches", "wrmeta", "ingest"],
    "wrmeta": ["wrmeta", "ingest"],
    "ingest": ["ingest"],
    "china": ["china", "tencent", "ingest"],
    # first start of an empty install (e.g. a fresh Umbrel app): everything, items first
    "first-run": ["items-cached", "champions-cached", "wildlegends-cached", "china", "tencent", "wrmeta-cached", "patches", "classes", "splash",
                  "videos", "ingest"],
}
COOLDOWN = timedelta(minutes=30)  # a manual run of the same job is refused this soon after the last one
_lock = threading.Lock()
_current = {"job": None, "step": None, "run": None}


def now():
    return datetime.now(timezone.utc).astimezone()


def current():
    return dict(_current)


def run_job(job, trigger="schedule"):
    """Run a job synchronously. Returns the run id, or None when another job is running."""
    if not _lock.acquire(blocking=False):
        return None
    try:
        LOGS.mkdir(parents=True, exist_ok=True)
        started = now()
        log = LOGS / f"{started:%Y%m%d-%H%M%S}-{job}.log"
        with connect() as con:
            run_id = con.execute("INSERT INTO runs (job, trigger, started, status, log) VALUES (?, ?, ?, 'running', ?)",
                                 (job, trigger, started.isoformat(timespec="seconds"), log.name)).lastrowid
        _current.update(job=job, run=run_id)
        summary, failed = [], []
        env = dict(os.environ, WR_DATA_DIR=str(ROOT), PYTHONUNBUFFERED="1")
        with log.open("w", encoding="utf-8") as fh:
            for step in JOBS[job]:
                _current["step"] = step
                fh.write(f"\n===== {step} ({now():%H:%M:%S}) =====\n")
                fh.flush()
                p = subprocess.run([sys.executable, "-m", *STEPS[step]], cwd=BACKEND, env=env,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                fh.write(p.stdout)
                lines = [x for x in p.stdout.strip().splitlines() if x.strip()]
                last = lines[-1] if lines else ""
                if p.returncode != 0:
                    failed.append(step)
                    summary.append(f"{step}: FAILED (exit {p.returncode}) {last[:200]}")
                else:
                    summary.append(f"{step}: {last[:300]}")
        status = "ok" if not failed else ("failed" if len(failed) == len(JOBS[job]) else "partial")
        with connect() as con:
            con.execute("UPDATE runs SET finished=?, status=?, summary=? WHERE id=?",
                        (now().isoformat(timespec="seconds"), status, "\n".join(summary), run_id))
        return run_id
    finally:
        _current.update(job=None, step=None, run=None)
        _lock.release()


def start_job(job, trigger="manual"):
    """Start a job in a background thread. Returns (ok, message)."""
    if job not in JOBS:
        return False, "unknown job"
    if _lock.locked():
        return False, f"busy: {_current.get('job')} is running"
    with connect() as con:
        r = con.execute("SELECT started FROM runs WHERE job=? AND trigger='manual' ORDER BY id DESC LIMIT 1",
                        (job,)).fetchone()
    if trigger == "manual" and job != "ingest" and r and now() - datetime.fromisoformat(r["started"]) < COOLDOWN:
        return False, "ran less than 30 minutes ago"
    threading.Thread(target=run_job, args=(job, trigger), daemon=True).start()
    return True, "started"


def patch_check():
    """One request to riftpatchnotes' home page. A new patch name runs the items job."""
    try:
        req = urllib.request.Request("https://www.riftpatchnotes.com/", headers={"User-Agent": "Mozilla/5.0"})
        html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    except Exception as e:
        set_kv("patch_check", {"at": now().isoformat(timespec="seconds"), "error": str(e)})
        return
    m = re.search(r"/patch/wild-rift-patch-notes-(\d+)-(\d+)([a-z]?)", html)
    patch = f"{m.group(1)}.{m.group(2)}{m.group(3)}" if m else None
    known = get_kv("items_patch")
    set_kv("patch_check", {"at": now().isoformat(timespec="seconds"), "patch": patch, "known": known})
    if patch and patch != known:
        if known is None:  # first check: the item data on disk is assumed current
            set_kv("items_patch", patch)
        elif run_job("items", "patch") is not None:
            set_kv("items_patch", patch)


def start_scheduler():
    from apscheduler.schedulers.background import BackgroundScheduler
    s = BackgroundScheduler(timezone=TZ)
    s.add_job(run_job, "cron", hour=NIGHTLY_HOUR, minute=0, args=["nightly"], id="nightly",
              misfire_grace_time=3 * 3600, coalesce=True)
    s.add_job(run_job, "cron", day_of_week="sun", hour=4, minute=0, args=["wrmeta"], id="wrmeta",
              misfire_grace_time=6 * 3600, coalesce=True)
    s.add_job(patch_check, "interval", hours=6, id="patch-check", next_run_time=now() + timedelta(minutes=2),
              coalesce=True)
    with connect() as con:
        has_data = con.execute("SELECT 1 FROM kv WHERE key='bootstrap'").fetchone()
    if not has_data:  # nothing ingested yet (new install, or the first run was cut off): crawl everything, soon
        s.add_job(run_job, "date", run_date=now() + timedelta(seconds=20), args=["first-run", "first-start"],
                  id="first-run")
    s.start()
    with connect() as con:  # a server restart mid-job leaves a "running" row behind
        con.execute("UPDATE runs SET status='interrupted', finished=? WHERE status='running'",
                    (now().isoformat(timespec="seconds"),))
    return s
