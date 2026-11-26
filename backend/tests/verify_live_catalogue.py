import argparse
import csv
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen


def main() -> None:
    parser = argparse.ArgumentParser(description="Check saved recommendation results through the live API.")
    parser.add_argument("api_base", help="For example, http://127.0.0.1:8080/api")
    args = parser.parse_args()
    tests = Path(__file__).resolve().parent
    with (tests / "fixtures/evaluation-results.csv").open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    profiles = json.loads((tests.parent / "evaluation/profiles.json").read_text(encoding="utf-8"))

    def request(preferences):
        req = Request(
            args.api_base.rstrip("/") + "/recommendations",
            data=json.dumps(preferences).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urlopen(req, timeout=10) as response:
            return json.load(response)

    payloads = []
    for profile in profiles:
        payload = request(profile["preferences"])
        actual = [(meal["meal_id"], meal["recommendation_score"], meal["explanation"]) for meal in payload["recommendations"]]
        expected = [
            (int(row["meal_id"]), float(row["score"]), row["explanation"])
            for row in rows
            if row["profile_id"] == profile["profile_id"]
        ]
        if actual != expected:
            raise SystemExit(f"Recommendation mismatch for {profile['profile_id']}")
        payloads.append(payload)

    empty = request({"health_goal": "balanced", "diet_type": "vegan", "max_calories": 100, "max_preparation_time_minutes": 60})
    if empty["recommendations"] or empty["eligible_meal_count"] != 0:
        raise SystemExit("Empty-result verification failed")
    payloads.append(empty)
    digest = hashlib.sha256(json.dumps(payloads, sort_keys=True).encode()).hexdigest()
    print(f"{len(profiles)} profiles, {len(rows)} exact results. Full response SHA-256 {digest}")


if __name__ == "__main__":
    main()
