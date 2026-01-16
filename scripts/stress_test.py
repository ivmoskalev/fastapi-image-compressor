import io
import multiprocessing as mp
import statistics
import sys
import time

import requests
from PIL import Image

BASE_URL = "http://localhost:8000"
NUM_WORKERS = 12
POLL_INTERVAL = 0.1
MAX_POLL_TIME = 60


def generate_test_image() -> bytes:
    img = Image.new("RGB", (1024, 768), (100, 150, 200))
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)
    return buffer.getvalue()


def upload_and_poll(worker_id: int) -> dict[str, int | bool | float | str]:
    start = time.time()

    try:
        img_data = generate_test_image()

        resp = requests.post(
            f"{BASE_URL}/images/process",
            files={"file": ("test.png", img_data, "image/png")},
            timeout=30,
        )

        if resp.status_code != 202:
            return {
                "worker_id": worker_id,
                "success": False,
                "elapsed": time.time() - start,
                "error": f"Upload failed: {resp.status_code}",
            }

        job_id = resp.json()["job_id"]

        poll_start = time.time()
        while time.time() - poll_start < MAX_POLL_TIME:
            status_resp = requests.get(
                f"{BASE_URL}/jobs/{job_id}",
                timeout=10,
            )
            status = status_resp.json()

            if status["status"] == "done":
                result_resp = requests.get(
                    f"{BASE_URL}/jobs/{job_id}/result",
                    timeout=30,
                )
                if result_resp.status_code != 200:
                    return {
                        "worker_id": worker_id,
                        "success": False,
                        "elapsed": time.time() - start,
                        "error": f"Result fetch failed: {result_resp.status_code}",
                    }

                return {
                    "worker_id": worker_id,
                    "success": True,
                    "elapsed": time.time() - start,
                    "result_size": len(result_resp.content),
                }

            if status["status"] == "failed":
                return {
                    "worker_id": worker_id,
                    "success": False,
                    "elapsed": time.time() - start,
                    "error": f"Job failed: {status.get('error', 'unknown')}",
                }

            time.sleep(POLL_INTERVAL)

        return {
            "worker_id": worker_id,
            "success": False,
            "elapsed": time.time() - start,
            "error": "Timeout waiting for job completion",
        }

    except Exception as e:
        return {
            "worker_id": worker_id,
            "success": False,
            "elapsed": time.time() - start,
            "error": str(e),
        }


def main() -> None:
    print(f"Starting stress test with {NUM_WORKERS} parallel workers")
    print(f"Target: {BASE_URL}")
    print("-" * 50)

    with mp.Pool(NUM_WORKERS) as pool:
        results = pool.map(upload_and_poll, range(NUM_WORKERS))

    successes = [r for r in results if r["success"]]
    failures = [r for r in results if not r["success"]]

    print("\nResults:")
    print(f"  Successes: {len(successes)}/{NUM_WORKERS}")
    print(f"  Failures:  {len(failures)}/{NUM_WORKERS}")

    if successes:
        latencies = [float(r["elapsed"]) for r in successes]
        latencies.sort()
        print("\nLatency (successful requests):")
        print(f"  Min: {min(latencies):.2f}s")
        print(f"  Max: {max(latencies):.2f}s")
        print(f"  Avg: {statistics.mean(latencies):.2f}s")
        print(f"  p50: {latencies[len(latencies) // 2]:.2f}s")
        print(f"  p95: {latencies[int(len(latencies) * 0.95)]:.2f}s")

    if failures:
        print("\nFailures:")
        for f in failures:
            print(f"  Worker {f['worker_id']}: {f['error']}")

    sys.exit(0 if len(failures) == 0 else 1)


if __name__ == "__main__":
    main()
