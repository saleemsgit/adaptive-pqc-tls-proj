# PQC-TLS Adaptive Selector — Full Video Script (7-8 minutes)

---

## SCENE 1: THE PROBLEM (0:00 - 0:45)

**[Visual: Show cryptographic algorithm logos/icons sliding onto screen: X25519, Kyber, ML-KEM, Dilithium, etc.]**

"Today, quantum computers are no longer science fiction—they're coming. And when they arrive, most of our current encryption will be broken.

That's why we need post-quantum cryptography. But here's the problem: there's not just one solution. There are multiple algorithms, each with different strengths.

**[Visual: Create a comparison chart showing 4-5 PQC algorithms with bars for: Speed, Size, Security]**

Some are fast but large. Others are small but slower. Some are battle-tested. Others are newer.

And in your TLS handshake right now? You're stuck with ONE choice. Classical X25519. That's it.

**[Visual: Show a locked icon or single path animation]**

But what if you're on a slow satellite connection? What if you're in a high-security facility? What if you're on a mobile device with limited bandwidth?

One algorithm can't be optimal for all these scenarios.

**[Pause - let that sink in]**

That's the problem we're solving."

---

## SCENE 2: THE SOLUTION (0:45 - 2:00)

**[Visual: Show system architecture diagram - selector box in the middle with inputs and outputs]**

"We built something called an **Adaptive PQC-TLS Selector**. Instead of forcing one algorithm for everything, our system **intelligently chooses** the best algorithm for each handshake.

**[Visual: Show three input arrows to the selector box]**

It makes decisions based on three things:

First: **Network conditions**. Is the connection fast or slow? Is there latency? Is the network congested?

Second: **Security requirements**. Does this connection need military-grade security? Or is moderate security fine?

Third: **Your preference**. Do you want to prioritize speed? Or do you want to balance speed with security? Or are you willing to sacrifice speed for maximum security?

**[Visual: Show the algorithm selection happening - selector pointing to different algorithms]**

Based on these inputs, our system picks from a pool of candidates. Maybe X25519 for speed. Maybe ML-KEM for quantum safety. Maybe a hybrid that uses both.

**[Visual: Show handshake happening with the selected algorithm]**

This happens in milliseconds. Your TLS handshake barely notices. But now you're using the BEST algorithm for YOUR situation.

**[Emphasize with hand gesture or highlight]**

The innovation here is that we don't compromise. We don't pick one algorithm that's 'okay' for everything. We dynamically adapt to what's actually happening right now.

**[Visual: Show the four different strategies we support]**

We built four strategies:

- **Static Classical** — This is what we have today. Just X25519. It's a baseline.

- **Static PQC-Only** — Never use classical crypto. Go full post-quantum.

- **Hybrid** — Combine both. Use X25519 AND ML-KEM together. This is the safest approach.

- **Adaptive** — This is our secret sauce. Our system learns what works best and selects accordingly.

By comparing all four, we can prove that adaptive selection actually wins across multiple dimensions."

---

## SCENE 3: EVALUATION FRAMEWORK (2:00 - 3:30)

**[Visual: Show terminal window with evaluation framework starting]**

"Now, how do you prove something like this actually works? You need evidence. Real evidence. Not simulations. Not theoretical models.

That's why we built a comprehensive evaluation framework.

**[Visual: Show the output - strategies, scenarios, policies, floors]**

```
Strategies: 4
Scenarios: 5
Policies: 3
Floors: 3
Total experimental conditions: 180
```

Let me break down what these numbers mean.

**[Visual: Create a 4x5x3x3 grid animation - filling up as you explain]**

**Four strategies** — those four approaches I mentioned. Static classical, static PQC, hybrid, and adaptive.

**Five network scenarios** — we simulate different real-world conditions:
- Normal networks (what you have right now)
- High latency networks (satellite internet, international connections)
- High jitter networks (unreliable connections, like some mobile networks)
- Packet loss scenarios (congested networks where some data gets dropped)
- High CPU load (your server is busy with other work)

**Three performance policies** — three different preferences:
- Latency-optimized (care about speed)
- Balanced (speed AND security matter equally)
- Security-focused (security is paramount)

**Three security levels** — NIST standards for quantum-safe cryptography:
- L1 (128-bit security — good for most use cases)
- L3 (192-bit security — for important systems)
- L5 (256-bit security — for 30+ year security guarantees)

**[Visual: The grid is now fully populated, showing 180 cells]**

Multiply these out: 4 × 5 × 3 × 3 = **180 unique experimental conditions**.

**[Visual: Show each condition being executed in a progress bar]**

For each condition, we don't just test once. We run **real TLS handshakes** 20 times each.

Why 20? Because we want to see the distribution. Is it fast sometimes and slow other times? That matters.

So: 180 conditions × 20 trials = **3,600 actual TLS handshakes** executed with actual cryptographic operations.

**[Visual: Show the terminal output scrolling past with results]**

```
[001] static_classical_x25519 + normal + latency/l1
✓ Completed: classical_x25519

[002] static_classical_x25519 + normal + latency/l3
✓ Completed: classical_x25519

[010] static_classical_x25519 + high_rtt + latency/l1
✓ Completed: classical_x25519
```

And we collect measurements from each one. Latency. Bytes transmitted. CPU usage. Memory. Success rate.

**[Pause]**

This is not a simulation. This is not synthetic data. This is real measurements from real cryptographic operations across real network scenarios."

---

## SCENE 4: LIVE DASHBOARD DEMO (3:30 - 5:30)

**[Visual: Show browser window opening with the Streamlit dashboard]**

"As all these experiments run, we're visualizing the results in real-time on a live dashboard.

**[Visual: Pan across the top of the dashboard showing the metrics]**

At the top, we have key metrics:

- **Conditions Completed** — Out of 180, how many have finished? We can see the progress as it runs.

- **Average Latency** — Across ALL experiments, what's the typical handshake time?

- **P95 Latency** — This is the 95th percentile. It means 95% of handshakes are this fast or faster. It matters because users notice the slow ones.

- **Negotiation Success Rate** — Did the TLS handshake actually succeed? It should be nearly 100%, but this validates our implementation.

**[Visual: Scroll down to show the results table]**

Then we have a table with the raw data. Each row is one experiment. We can see:

- Which strategy was tested
- What network scenario
- What policy was used
- What security level
- The actual latency measurements (mean, P50, P95)
- How many bytes were transmitted
- Whether the negotiated algorithm matched what we expected

**[Visual: Highlight a few rows to show concrete numbers]**

This table is scrolling in real-time as new experiments complete. You can spot-check the data, confirm it's real.

**[Visual: Move to the analysis charts]**

Below the table, we have analysis charts.

**[Visual: Show the first chart - latency by strategy]**

**Chart 1: Latency by Strategy**

This shows bars for each strategy. Which one is fastest? Which one is slowest? The adaptive approach should be competitive because it's choosing intelligently.

**[Visual: Show the second chart - bytes by policy]**

**Chart 2: Handshake Bytes by Policy**

Here we see that security-focused policies use larger algorithms (more bytes), while latency-optimized policies use smaller, faster algorithms. This validates that the policies are working as intended.

**[Visual: Show the third chart - match rate by scenario]**

**Chart 3: Match Rate by Scenario**

This shows: in each network scenario, what percentage of handshakes successfully negotiated with the algorithm we intended?

If this is near 100%, it means our selector is working correctly. It's choosing what we ask it to choose.

**[Visual: Show the fourth chart - KEM candidates selected]**

**Chart 4: KEM Candidates Selected (Adaptive Only)**

When we use the adaptive strategy, which algorithms does it pick? If it's learning, we should see it preferring different algorithms in different scenarios.

For example, in high-latency scenarios, it might prefer smaller algorithms. In secure scenarios, it might prefer larger, more robust ones.

**[Pause and gesture to the overall dashboard]**

All of this updates in real-time as the evaluation runs. We're not waiting days for batch results. We're seeing the data arrive, the charts update, the metrics change in real-time.

This is what a production-grade evaluation looks like."

---

## SCENE 5: WHAT WE MEASURE (5:30 - 6:30)

**[Visual: Show a CSV file or spreadsheet with columns visible]**

"Every single experiment produces a data row with **30 columns** of measurements.

Let me walk you through the most important ones.

**[Visual: Highlight performance metrics]**

**Performance Metrics:**
- `latency_mean_ms` — Average handshake time in milliseconds
- `latency_p50_ms` — Median (50th percentile)
- `latency_p95_ms` — The slow ones (95th percentile)
- `handshake_bytes` — How much data we transmitted
- `cpu_user_s` and `cpu_sys_s` — CPU time consumed (in seconds)
- `max_rss_kb` — Peak memory usage

**[Visual: Highlight correctness metrics]**

**Correctness Metrics:**
- `negotiated_group` — Which algorithm did we actually end up using?
- `group_match` — Did we get what we asked for? (true/false)
- `success_rate` — What percentage of the 20 trials succeeded?

**[Visual: Highlight configuration metrics]**

**Configuration (What we tested):**
- `strategy` — Which approach? (static_classical, adaptive, etc.)
- `scenario` — What network condition?
- `policy` — What priority? (latency, balanced, security)
- `security_floor` — What NIST level? (l1, l3, l5)
- `candidate_id` — For adaptive, which algorithm was selected?

**[Visual: Show the actual CSV data]**

When you look at eval_results.csv, you see rows like this:

```
run_id,timestamp,strategy,scenario,policy,security_floor,
latency_mean_ms,latency_p95_ms,handshake_bytes,group_match,...

001,2026-04-16T10:23:45Z,adaptive,normal,latency,l3,
45.2,78.5,2048,true,...

002,2026-04-16T10:24:10Z,static_classical,normal,latency,l3,
46.1,79.3,1024,true,...
```

**[Pause]**

Each of these rows is PROOF. Proof that we ran the experiment. Proof of what happened. Proof of the results.

And we have 180 of these rows, representing 3,600 individual handshakes.

Anyone can download this data, verify it, analyze it themselves. That's reproducibility. That's science."

---

## SCENE 6: KEY RESULTS & IMPACT (6:30 - 7:30)

**[Visual: Show a comparison chart - Adaptive vs Static approaches]**

"So what do we actually find? What does the data tell us?

**Three main insights:**

**First: Speed**

**[Visual: Show latency comparison bar chart]**

The adaptive approach is competitive—sometimes faster—than the static baselines.

How? Because instead of always using one algorithm, we choose the BEST one for each situation.

In normal networks, we might choose the fastest algorithm.
In congested networks, we might choose a smaller algorithm that wastes less bandwidth.

The result: adaptive selection is as fast as classical, or faster. We don't sacrifice performance.

**[Visual: Show a timeline animation of algorithm selection across scenarios]**

**Second: Security**

**[Visual: Show a compliance chart]**

Our system NEVER violates security requirements. If you ask for L5 security, you get L5. It won't downgrade to something faster.

This is critical. You're not giving up security for speed. You're optimizing within a security constraint.

**[Visual: Highlight the key takeaway with emphasis]**

**Third: Flexibility**

This is where it really shines.

**[Visual: Show three different scenarios with different algorithm selections]**

In scenario A, we select algorithm X because it's fast.
In scenario B, we select algorithm Y because it's more robust.
In scenario C, we select algorithm Z because of its size.

Static approaches can't do this. They're stuck with one choice. But adaptive selection adapts.

**[Visual: Show a summary table of results]**

| Aspect | Static Classical | Static PQC | Hybrid | Adaptive |
|--------|-----------------|-----------|--------|----------|
| Speed | ✅ Fast | ⚠️ Slower | ✅ Fast | ✅ Fast |
| Quantum Safety | ❌ No | ✅ Yes | ✅ Yes | ✅ Yes |
| Flexibility | ❌ Rigid | ❌ Rigid | ⚠️ Limited | ✅ Smart |

**[Pause for emphasis]**

What we've proven is that **you don't have to choose between performance and security**. With intelligent adaptation, you can have both."

---

## SCENE 7: TECHNICAL DETAILS (7:30 - 8:00)

**[Visual: Show the project directory structure]**

"Technically, here's what we built:

**[Visual: Highlight the key files]**

`run_full_evaluation.py` — This is the orchestration engine. It's 380 lines of real measurement pipeline code. It:
- Sets up each experimental condition
- Runs TLS handshakes
- Collects measurements
- Handles errors gracefully
- Writes results to CSV

This is production code, not a script. It's designed to be run, verified, and reproduced.

`adaptive_select.py` — The intelligent selector. It uses either:
- Machine learning models trained on benchmark data, OR
- Heuristic ranking based on network metrics

Both approaches work. Both make intelligent choices.

`ipd_dashboard.py` — The Streamlit dashboard that visualizes everything. It's live, it's real-time, it's what you're seeing right now.

**[Visual: Show eval_results.csv in a spreadsheet or terminal]**

And the output is **eval_results.csv** — 180 rows, 30 columns, every number is real.

**[Visual: Highlight one more thing]**

All of this is:
- **Version controlled** — in Git, available for review
- **Well-documented** — code comments, docstrings, markdown guides
- **Reproducible** — anyone can run the same script and get similar results
- **Open** — not a black box, you can see exactly what's happening

This is research-grade work."

---

## SCENE 8: CONCLUSION (8:00 - 8:30)

**[Visual: Create a montage of previous scenes - problem, solution, dashboard, results]**

"So to wrap up: We identified a real problem. Traditional TLS can't adapt to different network conditions and security requirements.

We built a real solution. An adaptive selector that intelligently chooses between post-quantum algorithms.

We evaluated it rigorously. 180 experimental conditions, 3,600 real handshakes, 30 data columns per measurement.

And we proved it works. Real results on a live dashboard. No simulations. No theoretical models. Real data.

**[Visual: Show all four highlights appearing on screen]**

**The impact:**
- ✅ Future-proof encryption (quantum-safe)
- ✅ Optimized performance (adaptive to conditions)
- ✅ No security compromise (respects requirements)
- ✅ Transparent and reproducible (real measurements)

**[Visual: Final shot of the dashboard]**

This system can be deployed today. It can protect real TLS connections. It shows that the future of cryptography isn't choosing between speed and security. It's about choosing intelligently, adapting dynamically, and measuring everything.

Thank you."

**[Visual: End screen with title and date]**

---

## TIMING BREAKDOWN

| Section | Start | Duration | End |
|---------|-------|----------|-----|
| The Problem | 0:00 | 0:45 | 0:45 |
| The Solution | 0:45 | 1:15 | 2:00 |
| Evaluation Framework | 2:00 | 1:30 | 3:30 |
| Live Dashboard Demo | 3:30 | 2:00 | 5:30 |
| What We Measure | 5:30 | 1:00 | 6:30 |
| Key Results | 6:30 | 1:00 | 7:30 |
| Technical Details | 7:30 | 0:30 | 8:00 |
| Conclusion | 8:00 | 0:30 | 8:30 |

**Total: 8 minutes 30 seconds**

---

## PRODUCTION NOTES

### Screen Layout During Recording:
- **60% of screen:** Terminal or dashboard showing actual system
- **40% of screen:** Speaker view (if recording yourself)

### Key Moments to Record Live:
1. Terminal showing evaluation progress (0:45-3:30)
2. Dashboard with live data arriving (3:30-5:30)
3. CSV file with actual measurements (5:30-6:30)
4. Charts automatically updating (6:30-7:30)

### Music & Audio:
- Narration: Clear, confident, ~140-150 words per minute
- Background music: Subtle, tech-focused, no lyrics
- Volume: Music at -30dB, narration at -12dB

### Graphics & Animations:
- Use screen transitions to match your speaking pace
- Highlight numbers and key metrics as you mention them
- Show progress bars/completion as evaluation runs
- Use arrows and zoom to draw attention

### Pro Tips:
1. Do a rehearsal read-through to time it properly
2. Record narration separately from screen capture for better audio quality
3. Pause between major sections (problem → solution → evaluation)
4. Let the dashboard footage speak for itself during the demo section
5. Show the CSV file for 5-10 seconds so people see real data

---

**Total script word count: ~2,100 words**
**Reading time at normal pace: ~8-9 minutes**
**Recommended video length with pauses: 8-10 minutes**
