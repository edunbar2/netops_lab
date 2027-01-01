# “The event script prints nothing despite real alerts”

## See the empty result

Run the event correlator script on `AUTO_WS` to see what it prints right now.

On AUTO_WS:

```
python3 /root/lab/scripts/correlate_events.py
```

### What you should see

The script prints `0 events matched` and the prompt comes right back. Even though `/root/lab/api/events.json` holds `warning` and `critical` events, the script filters for uppercase `'CRITICAL'` and `'WARNING'` and misses them.

(`python3 <script.py>` is explained in “The script runs, but the fields it prints don’t look right”, and case sensitivity is explained in “How to read JSON and YANG”.)

### Why this matters

You now have a failing test to repeat after your fix. Silent scripts are easy to mistake for a quiet network when real alerts are actually being dropped.

## Match the lowercase severities

Change the script’s severity check from `('CRITICAL', 'WARNING')` to `('critical', 'warning')` so it matches the lowercase values in `/root/lab/api/events.json`.

On AUTO_WS:

```
sed -i "s/('CRITICAL', 'WARNING')/('critical', 'warning')/" /root/lab/scripts/correlate_events.py
```

### How it works

(`sed -i` is explained in “The script can’t find my router”.)

- The expression is wrapped in double quotes `"..."` here because the text inside it contains single quotes (`'CRITICAL'`, `'WARNING'`).

### What you should see

The command prints nothing when it succeeds, and your prompt returns.

### Why this matters

Python compares text character by character, including letter case. Matching the lowercase severity names used in the JSON data lets the filter catch the alerts.

## Prove that it’s fixed

Run the event correlator script again.

On AUTO_WS:

```
python3 /root/lab/scripts/correlate_events.py
```

### What you should see

```text
2026-04-30T10:01:00Z BR1 warning LINEPROTO-5-UPDOWN Ethernet0/0 changed state to down
2026-04-30T10:02:00Z BR1 critical OSPF-5-ADJCHG neighbor 10.160.13.1 Down
2 events matched
```

Both `BR1` alerts now appear: the `warning` line-protocol event on `Ethernet0/0` and the `critical` OSPF neighbor-down event.

### Why this matters

Running the same script again proves the case mismatch was the only reason those real alerts were hidden.
