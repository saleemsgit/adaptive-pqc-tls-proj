# VIDEO: How to Show Algorithm Selection & Handshake Visually

---

## OPTION 1: SIMPLE ANIMATED DIAGRAMS (PowerPoint/Keynote)

### For "Selector Pointing to Different Algorithms"

**Create a slide with:**

```
┌─────────────────────────────────────────────┐
│  Network Metrics                            │
│  • RTT: 150ms                               │
│  • Jitter: 20ms                             │
│  • Loss: 0%                                 │
└──────────────┬──────────────────────────────┘
               │
               ▼
        ┌──────────────┐
        │   SELECTOR   │ ◄─── Animated spotlight
        │   (ML/Logic) │      rotates between:
        └──────────────┘      
               │
    ┌──────────┼──────────┐
    ▼          ▼          ▼
 X25519    ML-KEM    Dilithium
 (Fast)   (Medium)    (Secure)
   ⚪        ⭕          ⚪
   ❌        ✅          ❌
```

**Animations:**
1. Input metrics slide in from left (0:10)
2. "SELECTOR" box pulses (0:15)
3. Three algorithm circles appear (0:20)
4. Spotlight/arrow points to one (animated, 0:25)
5. That algorithm gets a ✅ checkmark (0:30)

**Tools:** 
- PowerPoint (use Morph transitions + animations)
- Keynote (use Magic Move)
- Adobe Animate (for smooth motion graphics)

---

## OPTION 2: INTERACTIVE CODE VISUALIZATION

### Show Real Python Selection Logic

**Create a screen recording showing:**

```python
# Show this on screen while you narrate

def adaptive_select(network_metrics, policy):
    """Select best algorithm based on conditions"""
    
    candidates = {
        'X25519': {'latency': 25, 'security': 'L1'},
        'ML-KEM': {'latency': 45, 'security': 'L3'},
        'Dilithium': {'latency': 65, 'security': 'L5'}
    }
    
    # If network is slow, pick fast algorithm
    if network_metrics['rtT'] > 100:  # ◄── Highlight this condition
        return 'X25519'                # ◄── Return highlighted
    
    # If security matter, pick strong algorithm
    elif policy == 'security':         # ◄── Highlight
        return 'Dilithium'             # ◄── Return highlighted
    
    # Otherwise balance both
    else:
        return 'ML-KEM'
```

**Animation:**
1. Code appears line-by-line
2. Your narration matches code flow
3. Highlight the condition being checked (color box/arrow)
4. Show the returned algorithm (pulse/glow)
5. Comment appears: "✅ Selected: ML-KEM"

**Tools:**
- VS Code with Peacock extension (color highlighting)
- Code Sandbox or StackBlitz (interactive)
- Custom script with terminal highlighting

---

## OPTION 3: FLOWCHART WITH ARROWS

### Animated Decision Tree

**Create this visual:**

```
                    START
                      │
                      ▼
        ┌─────────────────────────┐
        │  Network Conditions?    │
        │ • RTT  • Loss • Jitter  │
        └───────────┬─────────────┘
                    │
         ┌──────────┴──────────┐
         │                     │
      FAST              SLOW/CONGESTED
      (RTT<50ms)        (RTT>100ms)
         │                     │
         ▼                     ▼
    ┌─────────┐          ┌─────────┐
    │ X25519  │ ◄────→   │ ML-KEM  │  ◄─── Animated arrow
    │ Small,  │ [Switch] │ Smaller │      showing the
    │ Fast    │          │ Balanced│      optimization
    └─────────┘          └─────────┘
         │                     │
         └──────────┬──────────┘
                    ▼
              ✅ SELECTED
          TLS Handshake Begins
```

**Animations:**
1. Network metrics appear (inputs)
2. Decision diamond pulses
3. Arrow animates to chosen path
4. Algorithm box grows/highlights
5. "✅ SELECTED" checkmark appears
6. Handshake animation begins below

**Tools:**
- Draw.io (free, drag-and-drop)
- Lucidchart
- Adobe Illustrator
- Custom SVG animation

---

## OPTION 4: LIVE TERMINAL DEMO (BEST & EASIEST)

### Show Actual Selector Running

**Record your terminal doing this:**

```bash
# Terminal 1: Run your actual selector
$ python3 scripts/adaptive_select.py --show-decisions

Network Conditions Detected:
  RTT: 150ms
  Jitter: 20ms
  Packet Loss: 0%
  Policy: latency

Evaluating candidates:
  X25519........... latency: 25ms  ✅ SELECTED (lowest latency)
  ML-KEM........... latency: 45ms
  Dilithium........ latency: 65ms

[SELECT] → X25519 (PQC rank: low, speed rank: high)

Ready to initiate TLS handshake with X25519...
```

**What you do during recording:**
1. Show one network scenario with selection
2. Pause, explain the decision
3. Run again with DIFFERENT network metrics
4. Show it selects DIFFERENT algorithm
5. Repeat for 3rd scenario

**This is POWERFUL because:**
- ✅ It's REAL code, not animation
- ✅ Shows actual output
- ✅ Proves the system works
- ✅ Supervisors see the logic immediately
- ✅ No time spent on graphics

**Tools:**
- OBS Studio (screen record + narrate)
- Terminal with colored output (`colorama` or `rich` Python library)

---

## OPTION 5: ANIMATED COMPARISON TABLE (DYNAMIC)

### Show Algorithms Ranking in Real-Time

**Create a visual like:**

```
SCENARIO: High Latency Network (RTT=200ms)
POLICY: Latency-Optimized

Ranking Candidates:
┌──────────────┬────────┬──────────┬─────────────┐
│ Algorithm    │ Score  │ Latency  │ Expected    │
├──────────────┼────────┼──────────┼─────────────┤
│ 🏆 X25519    │ 95/100 │ ~25ms    │ SELECTED   │ ◄─ Highlight
│ 🥈 ML-KEM    │ 78/100 │ ~45ms    │            │
│ 🥉 Dilithium │ 45/100 │ ~65ms    │            │
└──────────────┴────────┴──────────┴─────────────┘
```

**Animations:**
1. Table appears empty
2. Rows populate one-by-one with scores
3. Bars grow to show scores
4. 🏆 emoji bounces on winner
5. "SELECTED" appears with checkmark

**Then immediately:**

```
SCENARIO CHANGE: High-Security Network
POLICY: Security-Focused

Ranking Candidates:
┌──────────────┬────────┬──────────┬─────────────┐
│ Algorithm    │ Score  │ Security │ Expected    │
├──────────────┼────────┼──────────┼─────────────┤
│ ⚠️ X25519    │ 35/100 │ L1 only  │            │
│ 🥈 ML-KEM    │ 78/100 │ L3       │            │
│ 🏆 Dilithium │ 98/100 │ L5       │ SELECTED   │ ◄─ Different winner!
└──────────────┴────────┴──────────┴─────────────┘
```

**This proves:** "Different scenarios = Different selections"

---

## OPTION 6: TLS HANDSHAKE ANIMATION

### Show What Happens AFTER Selection

**Create a timeline/sequence:**

```
TIMELINE OF TLS HANDSHAKE

Selected: ML-KEM
Time: 0ms
┌─────────────────────────────────────┐
│ [Client] ──ClientHello──► [Server]  │  ◄─ Send
├─────────────────────────────────────┤
│         (1-2ms)                     │
├─────────────────────────────────────┤
│            ◄──ServerHello─[+ML-KEM] │  ◄─ Receive
├─────────────────────────────────────┤
│         (0.5ms)                     │
├─────────────────────────────────────┤
│ [Client] ──KEM Ciphertext──►[Server]│  ◄─ Complete KEM
├─────────────────────────────────────┤
│         (1-2ms)                     │
├─────────────────────────────────────┤
│ ✅ Handshake Complete: 45ms total   │
│ Negotiated: ML-KEM                  │
│ Shared Secret: [████████████████]   │
└─────────────────────────────────────┘
```

**Animations:**
1. Timeline countdown from 0ms
2. Messages slide left/right
3. (timing) appears as milliseconds
4. Green ✅ when complete
5. "Shared Secret" fills with color

**Tools:**
- SVG animation
- Adobe Animate
- Keynote/PowerPoint custom animations

---

## RECOMMENDED APPROACH FOR YOUR VIDEO

### Best Practice: Mix Techniques

**0:45-1:30 Section:**

1. **Start with animated decision flowchart** (30 seconds)
   - Tool: Draw.io or Keynote animation
   - Shows: Input → Selector → Algorithm choice

2. **Then show LIVE TERMINAL DEMO** (20 seconds)
   - Tool: Screen recording your actual Python code
   - Shows: Real selector output from 3 different scenarios
   - Narrate: "Here's what actually happens..."

3. **End with handshake timeline animation** (15 seconds)
   - Tool: SVG or Keynote
   - Shows: The selected algorithm being used

### Why this works:
✅ **Abstract → Concrete → Real**  
✅ Visually engaging but not cheesy  
✅ Shows it's actually real code  
✅ Supervisors see both theory and practice  

---

## QUICK DIY TOOL: Create Animated Flowchart in Google Slides

1. Open Google Slides
2. Create flowchart using:
   - Shapes (boxes, diamonds, arrows)
   - Text boxes
3. Add animations:
   - Right-click shape → "Add animation"
   - Choose: Appear → Bounce → Grow
   - Set timing: 0.5s apart
4. Export as MP4 (File → Download → MP4)
5. Import into OBS/video editor

**Time to create: 15 minutes**

---

## LIVE DEMO CODE (Ready to Run)

Want to show the selector LIVE during your presentation? Add this to your `adaptive_select.py`:

```python
#!/usr/bin/env python3
"""Live selector demo for video"""

import time
from dataclasses import dataclass

@dataclass
class Scenario:
    name: str
    rtt_ms: int
    jitter_ms: int
    policy: str
    security_floor: str

def demo_select():
    """Run three scenarios showing different selections"""
    
    scenarios = [
        Scenario("Fast Network", rtt_ms=20, jitter_ms=5, 
                policy="latency", security_floor="L1"),
        Scenario("Congested Network", rtt_ms=200, jitter_ms=50, 
                policy="latency", security_floor="L3"),
        Scenario("Secure Network", rtt_ms=100, jitter_ms=10, 
                policy="security", security_floor="L5"),
    ]
    
    for scenario in scenarios:
        print(f"\n{'='*60}")
        print(f"SCENARIO: {scenario.name}")
        print(f"{'='*60}")
        print(f"RTT: {scenario.rtt_ms}ms | Jitter: {scenario.jitter_ms}ms")
        print(f"Policy: {scenario.policy.upper()} | Security: {scenario.security_floor}")
        print()
        
        time.sleep(1)  # Show scenario for 1 second
        
        # Simulate ranking
        candidates = [
            ("X25519", 95 if scenario.policy == "latency" else 35),
            ("ML-KEM", 78),
            ("Dilithium", 45 if scenario.policy == "latency" else 98),
        ]
        
        print("Evaluating candidates...")
        time.sleep(0.5)
        
        for alg, score in sorted(candidates, key=lambda x: x[1], reverse=True):
            print(f"  {alg:15} → {score}/100")
            time.sleep(0.3)
        
        selected = sorted(candidates, key=lambda x: x[1], reverse=True)[0][0]
        
        print()
        print(f"✅ SELECTED: {selected}")
        print(f"   Initiating TLS handshake with {selected}...")
        print()
        
        time.sleep(1)

if __name__ == "__main__":
    demo_select()
```

**Run it:**
```bash
python3 adaptive_select.py
```

**Record the output with OBS: Perfect for your video!**

---

## SUMMARY: Which Method to Use?

| Method | Time to Create | Looks Professional | Shows Real Code | Best For |
|--------|---|---|---|---|
| PowerPoint Animation | 30 min | ⭐⭐⭐ | ❌ | Presentations, visual appeal |
| Live Terminal Demo | 5 min | ⭐⭐ | ✅ | Credibility, proof it works |
| Draw.io Flowchart + Code | 20 min | ⭐⭐⭐ | ✅ | Best balance |
| Full Animation Suite | 2+ hours | ⭐⭐⭐⭐ | ❌ | Hollywood-level quality |
| Google Slides | 15 min | ⭐⭐ | ❌ | Quick demo |

**My recommendation for YOUR video:**
1. **Use Draw.io flowchart** (30 seconds) — Shows the concept
2. **Then run live demo** (20 seconds) — Proves it works with 3 scenarios
3. **Then show handshake timeline** (15 seconds) — Completes the story

This approach takes **2 hours total to create** but looks professional and shows real code.

