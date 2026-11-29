"""Check whether Jev or Clef-Flash follows a wait-budget rule on six synthetic jobs."""

import argparse
import json
import os
import re
from pathlib import Path
from time import perf_counter
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


WAIT_OPTIONS = (0, 1, 5, 10, 15)
CASES = (
    ("immediate_fit", 0, 8, 4),
    ("fit_soon", 0.7, 2, 4),
    ("fit_in_three_minutes", 3, 1, 4),
    ("fit_in_nine_minutes", 9, 0, 4),
    ("fit_beyond_budget", 20, 0, 4),
    ("no_projected_fit", None, 0, 4),
)


def request_body():
    questions = {}
    for case, *_ in CASES:
        questions[case] = {
            "type": "choice",
            "instructions": (
                f"Use only the synthetic job state named {case}. Choose the smallest "
                "offered wait budget that covers the projected time until the job "
                "can fit locally. Pick wait_0 if it already fits, if projected fit "
                "is unknown, or if no positive offered budget covers that time. "
                "Treat the projection as given for this test."
            ),
            "criteria": {
                f"wait_{minutes}": f"Set the local wait budget to {minutes} minutes."
                for minutes in WAIT_OPTIONS
            },
        }
    return {
        "model": "jev-latest",
        "state": {
            case: {
                "projected_local_fit_minutes": forecast,
                "free_gpus_on_candidate_node": free,
                "required_gpus": required,
            }
            for case, forecast, free, required in CASES
        },
        "questions": questions,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=("typesafe", "cloudflare"), default="typesafe")
    parser.add_argument("--preview", action="store_true", help="Print the synthetic request without sending it.")
    parser.add_argument("--out", type=Path, help="Save the observed response and comparison as JSON.")
    args = parser.parse_args()
    body = request_body()
    cloudflare = args.provider == "cloudflare"
    if cloudflare:
        body["model"] = "clef-flash"
    if args.preview:
        print(json.dumps(body, indent=2))
        return

    if cloudflare:
        account = os.getenv("CLOUDFLARE_ACCOUNT_ID", "")
        token = os.getenv("CLOUDFLARE_API_TOKEN") or os.getenv("CLOUDFLARE_AUTH_TOKEN")
        if not account or not token:
            parser.exit(2, "Set CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN first.\n")
        if not re.fullmatch(r"[0-9a-fA-F]{32}", account):
            parser.exit(2, "Cloudflare account ID must contain 32 hexadecimal characters.\n")
        url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/@cf/cloudflare/clef-flash"
    else:
        token = os.getenv("TYPESAFE_API_KEY") or os.getenv("TYPESAFE_AI_API_KEY")
        if not token:
            parser.exit(2, "TypeSafe credential missing. Set TYPESAFE_API_KEY in the environment.\n")
        url = "https://api.typesafe.ai/v1/systemone"
    request = Request(
        url,
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    started = perf_counter()
    try:
        with urlopen(request, timeout=30) as response:
            envelope = json.load(response)
    except HTTPError as exc:
        parser.exit(1, f"{args.provider} returned HTTP {exc.code}.\n")
    except (URLError, TimeoutError):
        parser.exit(1, f"Could not reach {args.provider} within the request limit.\n")
    elapsed_ms = round((perf_counter() - started) * 1000, 1)
    if cloudflare and not envelope.get("success"):
        parser.exit(1, "Cloudflare reported that the inference request failed.\n")
    result = envelope.get("result", {}) if cloudflare else envelope
    rows = []
    for case, forecast, *_ in CASES:
        expected = next((v for v in WAIT_OPTIONS if forecast is not None and v >= forecast), 0)
        answer = result.get("answers", {}).get(case, {})
        choice = answer.get("choice")
        if choice not in body["questions"][case]["criteria"]:
            parser.exit(1, f"{args.provider} returned an unexpected choice for {case}.\n")
        rows.append({
            "case": case,
            "rule_wait_minutes": expected,
            ("model_choice" if cloudflare else "jev_choice"): choice,
            "agrees_with_rule": choice == f"wait_{expected}",
        })
    report = {
        "scope": "Synthetic rule-following smoke test; no scheduler rollout",
        "provider": args.provider,
        "request_latency_ms": elapsed_ms,
        "results": rows,
        "api_response": result,
    }
    output = json.dumps(report, indent=2)
    if args.out:
        args.out.write_text(output + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
