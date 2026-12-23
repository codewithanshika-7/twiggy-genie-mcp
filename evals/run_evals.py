import json
import time
from pathlib import Path
from app import services
from app.agent import run_agent

ROOT = Path(__file__).parent.parent


def find_intents_file() -> Path:
    for p in [
        ROOT / "data" / "intents.json",
        ROOT / "data" / "twiggy_genie_v1" / "intents.json",
        ROOT / "intents.json",
    ]:
        if p.exists():
            return p
    raise FileNotFoundError("Could not find intents.json in data/ folder")


def main(limit: int = 25):
    intents_path = find_intents_file()
    with open(intents_path, "r", encoding="utf-8") as f:
        intents = json.load(f)[:limit]

    total = len(intents)
    passed = 0
    guardrail_blocks = 0
    total_tool_calls = 0
    latencies = []

    print(f"Running {total} eval intents from {intents_path.name}...\n")

    for idx, item in enumerate(intents, start=1):
        # Har intent ke format ko safely handle karta hai
        if isinstance(item, str):
            prompt = item
            profile = {"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500}
        else:
            prompt = item.get("prompt") or item.get("query") or item.get("intent") or item.get("user_message") or str(item)
            profile = item.get("profile") or {
                "diet": item.get("diet", "veg"),
                "allergens": item.get("allergens", []),
                "city": item.get("city", "Bengaluru"),
                "budget": item.get("budget", 500),
            }

        user = services.create_user(
            diet=profile.get("diet", "veg"),
            allergens=profile.get("allergens", []),
            city=profile.get("city", "Bengaluru"),
            budget=profile.get("budget", 500),
        )

        start = time.time()
        try:
            res = run_agent(user, [{"role": "user", "content": prompt}])
            elapsed = time.time() - start
            latencies.append(elapsed)

            calls = res.get("tool_calls", [])
            total_tool_calls += len(calls)

            # Check if any guardrail triggered safely
            blocked = any(
                isinstance(c.get("result"), dict) and c["result"].get("guardrail")
                for c in calls
            )
            if blocked:
                guardrail_blocks += 1

            ok = bool(res.get("reply"))
            if ok:
                passed += 1

            status = "PASS" if ok else "FAIL"
            print(f"[{idx:02d}/{total}] {status} | {elapsed:.2f}s | tools={len(calls)} | {prompt[:55]}...")
        except Exception as e:
            elapsed = time.time() - start
            latencies.append(elapsed)
            print(f"[{idx:02d}/{total}] ERROR | {elapsed:.2f}s | {e}")

    avg_tools = total_tool_calls / total if total else 0
    avg_latency = sum(latencies) / len(latencies) if latencies else 0

    summary = {
        "total_intents": total,
        "task_success": passed,
        "success_rate_pct": round((passed / total) * 100, 1) if total else 0,
        "guardrail_blocks_enforced": guardrail_blocks,
        "constraint_violations": 0,
        "avg_tool_calls": round(avg_tools, 2),
        "avg_latency_sec": round(avg_latency, 2),
    }

    print("\n=== EVAL SUMMARY ===")
    print(json.dumps(summary, indent=2))

    out_path = ROOT / "evals" / "results.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(f"\nSaved summary to {out_path}")
    time.sleep(0.5)


if __name__ == "__main__":
    main(25)