
import subprocess
import sys
import time
import json
from pathlib import Path

SCRIPT = Path(__file__).with_name("test_qwen_sequential_recovery_condition_b.py")
TRIALS = 10

LOG_DIR = Path(__file__).with_name("qwen_sequential_trial_logs_condition_b")
LOG_DIR.mkdir(exist_ok=True)


def main():
    results = []
    latencies = []

    print("=" * 65)
    print("QWEN 10-TRIAL SEQUENTIAL RECOVERY RELIABILITY TEST")
    print("=" * 65)

    for trial in range(1, TRIALS + 1):
        print(f"\nStarting trial {trial}/{TRIALS}...", flush=True)

        start = time.perf_counter()

        try:
            result = subprocess.run(
                [sys.executable, str(SCRIPT)],
                capture_output=True,
                text=True,
                timeout=600
            )

            elapsed = time.perf_counter() - start
            output = result.stdout + "\n" + result.stderr

            log_path = LOG_DIR / f"trial_{trial:02d}.txt"
            log_path.write_text(output, encoding="utf-8")

            passed = (
                result.returncode == 0
                and "Overall result: PASS" in output
            )

            status = "PASS" if passed else "FAIL"
            results.append(status)
            latencies.append(elapsed)

            print(f"Trial {trial}: {status}")
            print(f"Latency: {elapsed:.2f} seconds")
            print(f"Saved log: {log_path}")

            if not passed:
                print("Failure details:")
                print(output[-4000:])

        except subprocess.TimeoutExpired:
            elapsed = time.perf_counter() - start
            results.append("TIMEOUT")
            latencies.append(elapsed)
            print(f"Trial {trial}: TIMEOUT")

        except Exception as error:
            results.append("ERROR")
            print(f"Trial {trial}: ERROR - {error}")

    passed = results.count("PASS")
    failed = results.count("FAIL")
    timeouts = results.count("TIMEOUT")
    errors = results.count("ERROR")

    summary = {
        "model": "qwen3.5:9b",
        "trials": TRIALS,
        "successful": passed,
        "failed": failed,
        "timeouts": timeouts,
        "errors": errors,
        "recovery_reliability_percent": passed / TRIALS * 100,
        "trial_results": results,
        "latencies_seconds": latencies,
        "mean_latency_seconds": (
            sum(latencies) / len(latencies) if latencies else None
        )
    }

    summary_path = LOG_DIR / "summary.json"
    summary_path.write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8"
    )

    print("\n" + "=" * 65)
    print("FINAL RESULTS")
    print("=" * 65)

    for index, status in enumerate(results, start=1):
        print(f"Trial {index}: {status}")

    print("\nSuccessful:", passed)
    print("Failed:", failed)
    print("Timeouts:", timeouts)
    print("Errors:", errors)
    print(f"Recovery reliability: {passed}/{TRIALS} ({passed/TRIALS*100:.1f}%)")

    if latencies:
        print(f"Mean latency: {sum(latencies)/len(latencies):.2f} seconds")
        print(f"Minimum latency: {min(latencies):.2f} seconds")
        print(f"Maximum latency: {max(latencies):.2f} seconds")

    print("\nLogs directory:", LOG_DIR)
    print("Summary:", summary_path)


if __name__ == "__main__":
    main()
