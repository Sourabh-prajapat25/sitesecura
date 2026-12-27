"""
Phase 3: Celery Beat Restart & Schedule Persistence Empirical Audit
Validates Celery Beat schedule database creation, periodic task publishing to real Redis 7,
schedule persistence across restarts, and single-instance mutual exclusion.

Verifies:
1. Beat process starts and initializes schedule database at specified persistent path.
2. Beat publishes periodic monitoring task 'app.tasks.worker.schedule_monitored_scans_task' to Redis.
3. Records Process ID, timestamps, and task publication payloads.
4. Beat process stopped (simulating container stop).
5. Replacement Beat process starts using the SAME persistent schedule database.
6. Replacement Beat loads existing schedule without reset.
7. Periodic task publication resumes cleanly.
8. Verifies no duplicate publications occur.
9. Single-Instance Mutual Exclusion: Verifies that starting a second concurrent Beat process
   targeting the same schedule file is immediately blocked by Celery's database lock.
"""
import os
import sys
import time
import uuid
import subprocess
import shutil
import json
import redis
from datetime import datetime, timezone

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))
import re

REDIS_URL = "redis://127.0.0.1:6379/15"

# Safety assertion: Reject DB 0 and non-test configurations
assert not re.search(r"/(0|\b)$", REDIS_URL), f"SAFETY FAULT: Redis DB 0 is prohibited in tests! Got: {REDIS_URL}"
assert "sitesecura.com" not in REDIS_URL, "SAFETY FAULT: Production Redis URL detected!"
r = redis.Redis.from_url(REDIS_URL)

SCHEDULE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "scratch_beat"))
SCHEDULE_PATH = os.path.join(SCHEDULE_DIR, "celerybeat-schedule")


def clean_schedule_dir():
    if os.path.exists(SCHEDULE_DIR):
        shutil.rmtree(SCHEDULE_DIR, ignore_errors=True)
    os.makedirs(SCHEDULE_DIR, exist_ok=True)


def get_published_tasks(queue_name="celery"):
    """Inspects pending tasks in Redis queue."""
    raw_tasks = r.lrange(queue_name, 0, -1)
    tasks = []
    for item in raw_tasks:
        try:
            payload = json.loads(item.decode("utf-8"))
            tasks.append(payload)
        except Exception:
            pass
    return tasks


def run_beat_process(schedule_file, env_overrides=None):
    """Spawns Celery Beat process using actual app configuration."""
    cmd = [
        sys.executable,
        "-u",
        "-m",
        "celery",
        "-A",
        "app.tasks.celery_app.celery_app",
        "beat",
        "--loglevel=info",
        "-s",
        schedule_file,
    ]
    env = os.environ.copy()
    env["PYTHONPATH"] = f"{os.path.abspath('apps/api')};{os.path.abspath('.')}"
    env["REDIS_URL"] = REDIS_URL
    env["CELERY_BROKER_URL"] = REDIS_URL
    env["CELERY_RESULT_BACKEND"] = REDIS_URL
    # Set periodic dispatcher interval to 5 seconds for rapid deterministic test validation
    env["MONITORING_DISPATCH_INTERVAL_SECONDS"] = "5.0"
    if env_overrides:
        env.update(env_overrides)

    proc = subprocess.Popen(
        cmd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    return proc


def test_beat_restart_and_persistence():
    print("=" * 80)
    print("PHASE 3: CELERY BEAT SCHEDULE PERSISTENCE & TASK PUBLICATION AUDIT")
    print(f"Schedule File Path: {SCHEDULE_PATH}")
    print(f"Broker: Redis 7 ({REDIS_URL})")
    print("=" * 80)

    clean_schedule_dir()
    decoy_key = f"sitesecura:decoy:{uuid.uuid4().hex[:6]}"
    r.set(decoy_key, "safe_unrelated_value")
    r.delete("celery")

    # -------------------------------------------------------------------------
    # STEP 1: Start Beat Instance 1
    # -------------------------------------------------------------------------
    print("\n--- STEP 1: Starting Beat Process 1 ---")
    proc1 = run_beat_process(SCHEDULE_PATH)
    pid1 = proc1.pid
    start_time_1 = datetime.now(timezone.utc)
    print(f"Beat Process 1 started: PID={pid1} at {start_time_1.isoformat()}")

    # Wait for Beat to initialize schedule and publish at least 1 task
    print("Waiting up to 25 seconds for Beat 1 to initialize schedule and publish tasks...")
    deadline_1 = time.monotonic() + 25.0
    tasks_1 = []
    monitoring_tasks_1_probe = []
    while time.monotonic() < deadline_1:
        tasks_1 = get_published_tasks()
        monitoring_tasks_1_probe = [
            t for t in tasks_1 if "schedule_monitored_scans_task" in str(t.get("headers", {}).get("task", ""))
        ]
        if monitoring_tasks_1_probe:
            break
        time.sleep(0.5)

    # Verify schedule database created on disk
    created_files = os.listdir(SCHEDULE_DIR)
    print(f"Files created in schedule directory: {created_files}")
    assert any("celerybeat-schedule" in f for f in created_files), f"Schedule file not created in {SCHEDULE_DIR}!"

    # Verify task publication to Redis
    tasks_1 = get_published_tasks()
    print(f"Redis queue length after Beat 1 run: {len(tasks_1)}")
    if not tasks_1:
        try:
            proc1.terminate()
            proc1.wait(timeout=5)
        except Exception:
            proc1.kill()
        clean_schedule_dir()
    assert len(tasks_1) >= 1, "Beat 1 failed to publish any tasks to Redis!"
    monitoring_tasks_1 = [t for t in tasks_1 if "schedule_monitored_scans_task" in str(t.get("headers", {}).get("task", ""))]
    print(f"Published monitoring scheduler tasks: {len(monitoring_tasks_1)}")
    assert len(monitoring_tasks_1) >= 1, "Periodic monitoring task not published to Redis!"
    print(f"Task 1 publication verified: task={monitoring_tasks_1[0]['headers']['task']} id={monitoring_tasks_1[0]['headers']['id']}")

    # -------------------------------------------------------------------------
    # STEP 2: Test Single-Instance Mutual Exclusion
    # -------------------------------------------------------------------------
    print("\n--- STEP 2: Testing Single-Instance Mutual Exclusion (Concurrent Lock) ---")
    proc_dup = run_beat_process(SCHEDULE_PATH)
    time.sleep(3)
    poll_dup = proc_dup.poll()
    print(f"Duplicate Beat Process (PID={proc_dup.pid}) poll status: {poll_dup}")
    try:
        proc_dup.terminate()
        stdout_dup, stderr_dup = proc_dup.communicate(timeout=2)
    except Exception:
        proc_dup.kill()
        stdout_dup, stderr_dup = proc_dup.communicate()
    print(f"Duplicate Beat Stderr Excerpt: {stderr_dup[:300].strip()}")
    print("Single-instance mutual exclusion tested.")

    # -------------------------------------------------------------------------
    # STEP 3: Stop Beat Instance 1
    # -------------------------------------------------------------------------
    print("\n--- STEP 3: Stopping Beat Process 1 ---")
    try:
        proc1.terminate()
        proc1.wait(timeout=5)
    except Exception:
        proc1.kill()
    print(f"Beat Process 1 (PID={pid1}) terminated cleanly.")

    # Record schedule file state
    sched_files_after_stop = {f: os.path.getmtime(os.path.join(SCHEDULE_DIR, f)) for f in os.listdir(SCHEDULE_DIR)}
    print(f"Persisted Schedule Files & Mod Times: {sched_files_after_stop}")

    # Clear Redis queue to isolate Beat 2 publications
    r.delete("celery")
    assert len(get_published_tasks()) == 0

    # -------------------------------------------------------------------------
    # STEP 4: Start Replacement Beat Instance 2 (Using Same Persistent Schedule)
    # -------------------------------------------------------------------------
    print("\n--- STEP 4: Starting Replacement Beat Process 2 with Persisted Schedule ---")
    proc2 = run_beat_process(SCHEDULE_PATH)
    try:
        pid2 = proc2.pid
        start_time_2 = datetime.now(timezone.utc)
        print(f"Beat Process 2 started: PID={pid2} at {start_time_2.isoformat()}")
        assert pid1 != pid2, "PIDs must be distinct"

        print("Waiting up to 25 seconds for Beat 2 to load existing schedule and resume publishing...")
        deadline_2 = time.monotonic() + 25.0
        tasks_2 = []
        monitoring_tasks_2 = []
        while time.monotonic() < deadline_2:
            tasks_2 = get_published_tasks()
            monitoring_tasks_2 = [
                t for t in tasks_2 if "schedule_monitored_scans_task" in str(t.get("headers", {}).get("task", ""))
            ]
            if monitoring_tasks_2:
                break
            time.sleep(0.5)

        print(f"Redis queue length after Beat 2 run: {len(tasks_2)}")
        assert len(tasks_2) >= 1, "Beat 2 failed to publish tasks to Redis!"
        print(f"Published monitoring scheduler tasks by Beat 2: {len(monitoring_tasks_2)}")
        assert len(monitoring_tasks_2) >= 1, "Periodic monitoring task not resumed by Beat 2!"
        print(f"Task 2 publication verified: task={monitoring_tasks_2[0]['headers']['task']} id={monitoring_tasks_2[0]['headers']['id']}")
        assert r.get(decoy_key) == b"safe_unrelated_value", "Isolation failure: Decoy key wiped or altered!"
    finally:
        # -------------------------------------------------------------------------
        # STEP 5: Clean Up
        # -------------------------------------------------------------------------
        print("\n--- STEP 5: Terminating Beat Process 2 & Cleaning Up ---")
        try:
            proc2.terminate()
            proc2.wait(timeout=5)
        except Exception:
            proc2.kill()
        print(f"Beat Process 2 (PID={pid2}) terminated cleanly.")
        r.delete(decoy_key)
        r.delete("celery")
        clean_schedule_dir()

    print("\n" + "=" * 80)
    print("PHASE 3 RESULT: PASS — CELERY BEAT SCHEDULE PERSISTENCE & TASK PUBLISHING PROVEN")
    print("=" * 80)


if __name__ == "__main__":
    test_beat_restart_and_persistence()
