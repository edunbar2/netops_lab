# “The tool spotted an odd traffic spike”

## Read the task note

This lab has nothing to configure. Read the note on `AUTO_WS` and decide what kind of operations feature it describes.

On AUTO_WS:

```
cat /root/ccna/api/rest_task.txt
```

### How it works

(`cat` is explained in “The log server shows nothing from this router”, and the module context is introduced in “How programs talk to network devices”.)

- **Anomaly detection** (an AI/ML-assisted operations tool) studies normal network behavior over time to learn a baseline, then flags anything unusual—such as an unexpected traffic spike.
- A **fixed rule**—such as a **static route**—is typed by a person and always makes the same decision the same way. It does not learn from past data or adjust what counts as normal.

### What you should see

```text
A platform learns normal interface utilization and flags unusual traffic spikes. Proposed label: static route selection. Identify the correct operations concept.
```

- “learns normal interface utilization” and “flags unusual traffic spikes” describe **anomaly detection** (part of AI/ML-assisted operations and predictive analytics).
- The proposed label `static route selection` is wrong because a static route is a fixed, hand-entered routing rule—not a model that learns normal behavior.

### Why this matters

Spotting the difference between learned behavior (AI/ML anomaly detection) and fixed rules (static routing) helps you choose the right tool when monitoring or troubleshooting a network.
