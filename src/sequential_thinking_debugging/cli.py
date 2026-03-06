"""CLI entry point for Sequential Thinking Debugging."""

import argparse
import json
import sys
from pathlib import Path

from .core import DebuggingChain, load_chain


def main():
    parser = argparse.ArgumentParser(
        prog="seq-debug",
        description="Sequential thinking debugging framework",
    )
    sub = parser.add_subparsers(dest="command")

    start = sub.add_parser("start", help="Start a new debugging chain")
    start.add_argument("symptom", help="Description of the bug symptom")
    start.add_argument("--layers", nargs="+", help="System layers (name:description)")
    start.add_argument("--output", default="debug_chain.json", help="Output path")

    view = sub.add_parser("view", help="View a saved debugging chain")
    view.add_argument("path", help="Path to chain JSON")

    demo = sub.add_parser("demo", help="Run the audio skip bug demo from post 17")

    args = parser.parse_args()

    if args.command == "start":
        chain = DebuggingChain(symptom=args.symptom)
        if args.layers:
            for layer_spec in args.layers:
                parts = layer_spec.split(":", 1)
                name = parts[0]
                desc = parts[1] if len(parts) > 1 else name
                chain.add_layer(name, desc)
        chain.observe(f"Symptom: {args.symptom}")
        chain.save_chain(Path(args.output))
        print(f"Chain started with {len(chain.layers)} layers -> {args.output}")

    elif args.command == "view":
        data = load_chain(Path(args.path))
        print(f"Symptom: {data.get('symptom', 'unknown')}")
        print(f"Steps: {data.get('total_steps', 0)}")
        for step in data.get("steps", []):
            print(f"  Step {step['number']} [{step['type']}]: {step['content'][:100]}")
        rc = data.get("root_cause")
        if rc:
            print(f"\nRoot cause ({rc['layer']}): {rc['description']}")

    elif args.command == "demo":
        _run_demo()
    else:
        parser.print_help()


def _run_demo():
    """Reproduce the audio skip debugging chain from post 17."""
    chain = DebuggingChain(symptom="Audio stories skip first 3 seconds, ~12.5% of plays")
    chain.add_layer("react", "React audio player", ["React", "Web Audio API"])
    chain.add_layer("gateway", "API gateway", ["Node.js", "Express"])
    chain.add_layer("cdn", "CDN layer", ["CloudFront"])
    chain.add_layer("database", "PostgreSQL", ["PostgreSQL"])

    chain.add_constraint("failure_rate", 12.5, "%", "1 in 8 plays skip audio start")
    chain.observe("Audio skip is not random — 12.5% implies an 8-state cycle", layer="react")

    h1 = chain.hypothesize(
        "Race condition between fetch and play buffer",
        layer="react", predicted_behavior="Random failure rate, not fixed 12.5%",
    )
    chain.test_hypothesis(h1.id, "Race conditions produce variable rates, not fixed 1/8", passed=False)
    chain.eliminate(h1.id, "12.5% frequency contradicts random race condition", constraint="failure_rate")

    h2 = chain.hypothesize(
        "One of 8 CDN nodes serves different response headers",
        layer="cdn", predicted_behavior="CDN node 3 returns offset Content-Range",
    )
    chain.test_hypothesis(h2.id, "CDN node 3 returns Content-Range starting at byte 4096", passed=True)
    chain.observe("CDN response is correct given the offset it receives — trace backward", layer="cdn")

    h3 = chain.hypothesize(
        "Integer division truncation in chunk offset calculation",
        layer="database",
        predicted_behavior="offset = file_size // 8 occasionally falls inside 44-byte WAV header",
    )
    chain.test_hypothesis(h3.id, "For file_size where file_size % 8 produces header-boundary offset", passed=True)

    root = chain.confirm_root_cause(
        h3.id,
        mechanism="file_size // 8 truncates across 44-byte WAV header boundary",
        fix_description="offset = (file_size - 44) // 8 + 44",
    )

    chain.save_chain(Path("demo_debug_chain.json"))
    report = chain.generate_report()
    print(f"Demo complete: {report.total_steps} steps, {report.hypotheses_explored} hypotheses")
    print(f"Root cause: {root.description}")
    print(f"Fix: {root.fix_description}")
    print(f"Chain saved to demo_debug_chain.json")


if __name__ == "__main__":
    main()
