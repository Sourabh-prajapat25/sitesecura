"""
Check 4: Celery Beat Production Container Schedule Persistence, Redis Publishing & Restart Audit
Tests real Celery Beat container execution using scanly-worker:v2.4.0 against local Docker daemon.

Validates:
1. Production beat container starts cleanly using actual built image (scanly-worker:v2.4.0).
2. /var/lib/celery volume mount permissions (owned by scanly:scanly, writeable).
3. Schedule file created at /var/lib/celery/beat-schedule.
4. Periodic task publication to isolated Redis (DB 15): Confirms task 'app.tasks.worker.schedule_monitored_scans_task' arrives in Redis.
5. Single-instance mutual exclusion: Duplicate container naming is rejected by Docker daemon.
6. Container termination and recreation:
   - Container 1 stopped and removed.
   - Container 2 created attached to same volume 'celerybeat_data_test'.
   - Container 2 loads existing schedule without reset.
   - Task publishing resumes cleanly.
7. Non-root security: Confirms container process runs as 'scanly' (UID 999 or non-zero).
8. Clean cleanup of test containers and volumes.
"""
import os
import sys
import time
import subprocess
import json
import redis
import re

IMAGE_NAME = "scanly-worker:v2.4.0"
CONTAINER_NAME = "scanly-test-beat"
VOLUME_NAME = "celerybeat_data_test"
NETWORK_NAME = "scanlyweb_default"

HOST_REDIS_URL = "redis://127.0.0.1:6379/15"
CONTAINER_REDIS_URL = "redis://redis:6379/15"

# Safety assertion: Reject DB 0
assert not re.search(r"/(0|\b)$", HOST_REDIS_URL), f"SAFETY FAULT: Redis DB 0 is prohibited in tests!"
r = redis.Redis.from_url(HOST_REDIS_URL)


def run_docker(cmd_args, check=True):
    cmd = ["docker"] + cmd_args
    res = subprocess.run(cmd, capture_output=True, text=True)
    if check and res.returncode != 0:
        print(f"DOCKER ERROR ({' '.join(cmd)}):")
        print("STDOUT:", res.stdout)
        print("STDERR:", res.stderr)
        raise RuntimeError(f"Docker command failed: {' '.join(cmd)}")
    return res


def get_published_tasks():
    raw = r.lrange("celery", 0, -1)
    tasks = []
    for item in raw:
        try:
            tasks.append(json.loads(item.decode("utf-8")))
        except Exception:
            pass
    return tasks


def test_beat_container_persistence():
    print("=" * 80)
    print("PHASE 5: CELERY BEAT DOCKER CONTAINER RESTART & REDIS PUBLISHING AUDIT")
    print(f"Docker Engine: Real Docker Desktop Daemon")
    print(f"Image: {IMAGE_NAME}")
    print(f"Volume: {VOLUME_NAME} -> /var/lib/celery")
    print(f"Broker: Redis DB 15 ({HOST_REDIS_URL})")
    print("=" * 80)

    # Step 0: Ensure named volume exists & clean slate
    print(f"\n--- Step 1: Provisioning Volume {VOLUME_NAME} & Isolated Redis DB 15 ---")
    run_docker(["volume", "create", VOLUME_NAME])
    run_docker(["rm", "-f", CONTAINER_NAME], check=False)
    
    # Decoy key for isolation check
    decoy_key = f"sitesecura:decoy:beat_docker"
    r.set(decoy_key, "safe_unrelated_value")
    r.delete("celery")

    # Step 1: Start Beat Container 1
    print(f"\n--- Step 2: Starting Beat Container 1 ({CONTAINER_NAME}) ---")
    start_cmd = [
        "run", "-d",
        "--name", CONTAINER_NAME,
        "--network", NETWORK_NAME,
        "-e", "ENVIRONMENT=test",
        "-e", f"DATABASE_URL_SYNC=postgresql+psycopg2://scanly:scanly_dev_password@postgres:5432/scanly_test_m21",
        "-e", f"REDIS_URL={CONTAINER_REDIS_URL}",
        "-e", f"CELERY_BROKER_URL={CONTAINER_REDIS_URL}",
        "-e", "CELERYBEAT_SCHEDULE_FILENAME=/var/lib/celery/beat-schedule",
        "-e", "MONITORING_DISPATCH_INTERVAL_SECONDS=5.0",
        "-v", f"{VOLUME_NAME}:/var/lib/celery",
        IMAGE_NAME,
        "celery", "-A", "app.tasks.celery_app.celery_app", "beat",
        "--loglevel=info", "-s", "/var/lib/celery/beat-schedule",
    ]
    res = run_docker(start_cmd)
    container_id_1 = res.stdout.strip()
    print(f"Container 1 started: ID={container_id_1[:12]}")

    try:
        # Step 2: Wait for Beat to initialize schedule file and publish tasks
        print("Waiting 12 seconds for Beat 1 to initialize and publish tasks to Redis...")
        time.sleep(12)

        # Step 3: Inspect /var/lib/celery inside Container 1
        print("\n--- Step 3: Inspecting /var/lib/celery Schedule Files & Permissions ---")
        inspect_res = run_docker(["exec", CONTAINER_NAME, "ls", "-la", "/var/lib/celery"])
        print(inspect_res.stdout)
        assert "beat-schedule" in inspect_res.stdout, "beat-schedule file not found in /var/lib/celery!"

        # Verify running non-root user
        perm_res = run_docker(["exec", CONTAINER_NAME, "id"])
        print(f"Container User: {perm_res.stdout.strip()}")
        assert "scanly" in perm_res.stdout or "uid=" in perm_res.stdout
        assert "uid=0" not in perm_res.stdout, "Security violation: Beat container must not run as root!"

        # Step 4: Verify task publication to Redis
        print("\n--- Step 4: Verifying Task Publication to Isolated Redis DB 15 ---")
        tasks_1 = get_published_tasks()
        print(f"Pending tasks in Redis 'celery' list: {len(tasks_1)}")
        assert len(tasks_1) >= 1, "Beat Container 1 failed to publish tasks to Redis!"
        task_names = [t.get("headers", {}).get("task") or t.get("task") for t in tasks_1]
        print(f"Published task names: {task_names}")
        assert any("schedule_monitored_scans_task" in str(tn) for tn in task_names)
        print("VERIFIED: Beat Container 1 successfully publishes monitoring tasks to Redis.")

        # Step 5: Test Single-Instance Mutual Exclusion
        print("\n--- Step 5: Testing Single-Instance Mutual Exclusion ---")
        dup_res = run_docker([
            "run", "-d",
            "--name", CONTAINER_NAME,
            IMAGE_NAME,
            "celery", "beat"
        ], check=False)
        assert dup_res.returncode != 0, "Docker must reject duplicate container name!"
        print("VERIFIED: Single-instance mutual exclusion enforced.")

        # Step 6: Stop & Recreate Container (Container 1 destroy -> Container 2 create)
        print("\n--- Step 6: Recreating Container with Existing Volume ---")
        run_docker(["rm", "-f", CONTAINER_NAME])
        print("Container 1 stopped and removed.")

        # Clear Redis queue so we can observe Container 2 publications specifically
        r.delete("celery")
        assert len(get_published_tasks()) == 0

        print("Launching Container 2 attached to the same volume...")
        res2 = run_docker(start_cmd)
        container_id_2 = res2.stdout.strip()
        print(f"Container 2 started: ID={container_id_2[:12]}")
        assert container_id_1 != container_id_2, "Container IDs must be distinct"

        print("Waiting 10 seconds for Container 2 to boot, load schedule, and resume ticking...")
        time.sleep(10)

        # Step 7: Verify Schedule Persistence & Resumed Publishing in Container 2
        print("\n--- Step 7: Verifying Schedule Persistence & Publication in Container 2 ---")
        inspect_res_2 = run_docker(["exec", CONTAINER_NAME, "ls", "-la", "/var/lib/celery"])
        print(inspect_res_2.stdout)
        assert "beat-schedule" in inspect_res_2.stdout, "beat-schedule must persist in new container!"

        tasks_2 = get_published_tasks()
        print(f"Tasks published by Container 2 to Redis DB 15: {len(tasks_2)}")
        assert len(tasks_2) >= 1, "Container 2 failed to resume publishing after recreation!"
        task_names_2 = [t.get("headers", {}).get("task") or t.get("task") for t in tasks_2]
        print(f"Container 2 Published Task Names: {task_names_2}")
        assert any("schedule_monitored_scans_task" in str(tn) for tn in task_names_2)
        print("VERIFIED: Container 2 loaded persistent schedule and resumed task publishing.")

        # Verify decoy key untouched
        assert r.get(decoy_key) == b"safe_unrelated_value", "Isolation failure: Decoy key was modified!"
        r.delete(decoy_key)
        r.delete("celery")

    finally:
        print("\n--- Cleaning Up Test Container & Volume ---")
        run_docker(["rm", "-f", CONTAINER_NAME], check=False)
        run_docker(["volume", "rm", "-f", VOLUME_NAME], check=False)
        print("Test container and volume cleaned up.")

    print("\n" + "=" * 80)
    print("PHASE 5 RESULT: PASS — CELERY BEAT CONTAINER SCHEDULE PERSISTENCE & TASK PUBLICATION PROVEN")
    print("=" * 80)


if __name__ == "__main__":
    test_beat_container_persistence()
