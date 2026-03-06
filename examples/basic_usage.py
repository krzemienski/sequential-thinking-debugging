#!/usr/bin/env python3
"""Basic usage of sequential-thinking-debugging.

Demonstrates systematic root cause analysis:
1. Define system layers
2. Add quantitative constraints
3. Form and test hypotheses
4. Eliminate hypotheses that contradict constraints
5. Confirm root cause and generate report
"""

from pathlib import Path
from sequential_thinking_debugging.core import (
    DebuggingChain,
    SystemLayer,
    load_chain,
)


def main() -> None:
    # --- Reproduce the audio skip bug from Post 17 ---
    print("=== Sequential Debugging: Audio Skip Bug ===\n")

    # --- 1. Initialize chain with symptom ---
    chain = DebuggingChain(
        symptom="Audio playback skips every 4.2 seconds during streaming from SSE endpoint"
    )

    # --- 2. Map system layers ---
    chain.add_layer(
        "browser", "Web browser audio playback via Web Audio API",
        technologies=["Web Audio API", "AudioContext", "MediaSource"],
    )
    chain.add_layer(
        "sse-transport", "Server-Sent Events streaming layer",
        technologies=["EventSource", "HTTP/2", "chunked transfer"],
    )
    chain.add_layer(
        "backend", "Python FastAPI backend generating audio chunks",
        technologies=["FastAPI", "StreamingResponse", "asyncio"],
    )
    chain.add_layer(
        "tts-engine", "Text-to-speech synthesis engine",
        technologies=["Coqui TTS", "CUDA", "mel spectrogram"],
    )

    print(f"System layers: {[l.name for l in chain.layers]}\n")

    # --- 3. Add quantitative constraints ---
    chain.add_constraint(
        name="skip_interval",
        value=4.2,
        unit="seconds",
        description="Skips occur at exactly 4.2s intervals, never random",
    )
    chain.add_constraint(
        name="chunk_size",
        value=16384,
        unit="bytes",
        description="SSE chunks are 16KB each",
    )
    chain.add_constraint(
        name="audio_bitrate",
        value=128,
        unit="kbps",
        description="Audio stream is 128kbps MP3",
    )

    # --- 4. Form hypotheses ---
    h1 = chain.hypothesize(
        description="Browser garbage collection pauses audio decoding",
        layer="browser",
        predicted_behavior="GC pauses would show in DevTools Performance tab as jank spikes at 4.2s intervals",
        references=[1, 2],
    )

    h2 = chain.hypothesize(
        description="SSE reconnection drops audio chunks",
        layer="sse-transport",
        predicted_behavior="Network tab would show EventSource disconnects at 4.2s intervals",
        references=[1],
    )

    h3 = chain.hypothesize(
        description="Backend buffer flush timing creates 4.2s gaps in audio data",
        layer="backend",
        predicted_behavior="Server logs would show flush events at 4.2s intervals with brief pauses",
        references=[1, 2, 3],
    )

    print(f"Active hypotheses: {len(chain.active_hypotheses())}")
    for h in chain.active_hypotheses():
        print(f"  [{h.id}] {h.description}")

    # --- 5. Test and eliminate ---
    print("\n--- Testing hypotheses ---\n")

    # Test H1: Check browser DevTools
    chain.test_hypothesis(
        h1.id,
        "DevTools Performance tab shows no GC pauses at 4.2s intervals. "
        "Memory is stable at 45MB with minor 2MB sawtooth pattern.",
        passed=False,
    )
    chain.eliminate(
        h1.id,
        reason="No GC correlation with skip timing. Memory pattern is normal.",
        constraint="skip_interval",
    )
    print(f"  {h1.id} ELIMINATED: no GC correlation")

    # Test H2: Check network tab
    chain.test_hypothesis(
        h2.id,
        "Network tab shows continuous SSE connection with no reconnects. "
        "All chunks arrive on schedule. No gaps in EventSource events.",
        passed=False,
    )
    chain.eliminate(
        h2.id,
        reason="SSE connection is stable. No reconnects or dropped events.",
        constraint="skip_interval",
    )
    print(f"  {h2.id} ELIMINATED: SSE connection stable")

    # Test H3: Check server logs
    chain.test_hypothesis(
        h3.id,
        "Server logs show StreamingResponse.flush() called every 4.2 seconds "
        "due to asyncio.sleep(4.2) in the chunking loop. Audio buffer accumulates "
        "4.2s of audio then flushes all at once, causing playback stutter.",
        passed=True,
    )
    print(f"  {h3.id} CONFIRMED: flush timing matches skip interval")

    # --- 6. Confirm root cause ---
    print("\n--- Root Cause ---\n")

    root_cause = chain.confirm_root_cause(
        hypothesis_id=h3.id,
        mechanism="asyncio.sleep(4.2) in the streaming loop causes audio chunks "
                  "to buffer for 4.2 seconds then flush all at once. The browser "
                  "receives a burst of data followed by silence, creating audible skips.",
        fix_description="Replace asyncio.sleep(4.2) with continuous streaming using "
                        "asyncio.sleep(0.1) and a ring buffer that yields chunks as "
                        "they become available from the TTS engine.",
    )

    print(f"Layer: {root_cause.layer}")
    print(f"Description: {root_cause.description}")
    print(f"Mechanism: {root_cause.mechanism}")
    print(f"Fix: {root_cause.fix_description}")
    print(f"Found at step {root_cause.confirmed_at_step} of {root_cause.total_steps}")

    # --- 7. Generate and save report ---
    print("\n--- Report ---\n")

    report = chain.generate_report()
    print(f"Symptom: {report.symptom}")
    print(f"Total steps: {report.total_steps}")
    print(f"Layers investigated: {report.layers_investigated}")
    print(f"Hypotheses explored: {report.hypotheses_explored}")
    print(f"Hypotheses eliminated: {report.hypotheses_eliminated}")
    print(f"Constraints used: {report.constraints_used}")
    print(f"Duration: {report.duration_seconds:.2f}s")

    # Save chain
    output = Path("debug_chain.json")
    chain.save_chain(output)
    print(f"\nChain saved to {output}")

    # Verify load
    loaded = load_chain(output)
    print(f"Loaded chain: {loaded['total_steps']} steps, root cause: {loaded['root_cause'] is not None}")


if __name__ == "__main__":
    main()
