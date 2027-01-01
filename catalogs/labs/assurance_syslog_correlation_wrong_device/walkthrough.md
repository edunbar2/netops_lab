# Which router actually had the outage in these logs?

## See which device the correlator names

Run the correlation script on `AUTO_WS` to inspect the events it prints in time order.

On AUTO_WS:

```
python3 /root/lab/scripts/correlate_events.py
```

### How it works

- `python3` runs a Python script file from the command line.
- Each line starts with an ISO 8601 UTC timestamp such as `2026-04-30T10:01:00Z` (`T` separates the date and time, and `Z` means UTC), followed by the device name, severity, and message.
- **Event correlation** groups related events by timestamp so you can connect a cause (such as an interface dropping) to its immediate effect (such as an OSPF neighbor going down).

### What you should see

```text
2026-04-30T10:01:00Z BR1 warning LINEPROTO-5-UPDOWN Ethernet0/0 changed state to down
2026-04-30T10:02:00Z DIST1 critical OSPF-5-ADJCHG neighbor 10.160.13.1 Down
```

The first line reports `Ethernet0/0` going down on `BR1` at `10:01:00Z`. One minute later, at `10:02:00Z`, the second line reports `OSPF-5-ADJCHG neighbor 10.160.13.1 Down`, but it names `DIST1` instead of `BR1`.

### Why this matters

When an event record carries the wrong device name, responders investigate the wrong router during an outage.

## Correct the device for the OSPF event

Replace `"device": "DIST1"` with `"device": "BR1"` in `/root/lab/api/events.json`.

On AUTO_WS:

```
sed -i 's/"device": "DIST1"/"device": "BR1"/' /root/lab/api/events.json
```

### How it works

(`sed -i` and `s/old/new/` are explained in “The script can’t find my router”.)

- Including `"device": ` inside the search pattern makes sure you only replace the device field value, not any other mention of `DIST1`.

### What you should see

The command prints nothing when it succeeds, and your prompt returns.

### Why this matters

Fixing the mislabeled entry in `events.json` lets the correlator point both linked events at the same router.

## Prove that it’s fixed

Run the correlation script again.

On AUTO_WS:

```
python3 /root/lab/scripts/correlate_events.py
```

### What you should see

```text
2026-04-30T10:01:00Z BR1 warning LINEPROTO-5-UPDOWN Ethernet0/0 changed state to down
2026-04-30T10:02:00Z BR1 critical OSPF-5-ADJCHG neighbor 10.160.13.1 Down
```

Both the `10:01:00Z` `LINEPROTO-5-UPDOWN` event and the `10:02:00Z` `OSPF-5-ADJCHG` event now name `BR1`.

### Why this matters

With the device label corrected, the correlated timeline points consistently to `BR1`.
