# Why does the flow report show no top talkers?

## See the NetFlow summary

Print `/root/lab/telemetry/netflow_summary.json` on `AUTO_WS` to inspect the field names in each flow entry.

On AUTO_WS:

```
cat /root/lab/telemetry/netflow_summary.json
```

### How it works

(`cat` is explained in “The Wi-Fi keeps rejecting my laptop”, and JSON objects, arrays, and exact key names are explained in the lesson *How to read JSON and YANG*.)

- Each item in `"flows"` is one summarized traffic flow: `"src"` is the source IP, `"dst"` is the destination IP, and `"dport"` is the destination port (`443` is HTTPS).
- `"octets"` holds the byte count (an octet is an 8-bit byte), but the report script looks specifically for `"bytes"`.

### What you should see

```text
{
  "flows": [
    {"src": "10.160.20.100", "dst": "198.51.100.100", "dport": 443, "octets": 504000},
    {"src": "10.160.20.101", "dst": "198.51.100.100", "dport": 443, "octets": 487000}
  ]
}
```

Both flow entries use `"octets"` (`504000` and `487000`) instead of `"bytes"`.

### Why this matters

To a script, `"octets"` and `"bytes"` are two completely different keys. When the expected key is missing, the report finds no traffic volume and shows no top talkers.

## Use the field name the workflow expects

Rename every `"octets"` key in `/root/lab/telemetry/netflow_summary.json` to `"bytes"`.

On AUTO_WS:

```
sed -i 's/"octets"/"bytes"/g' /root/lab/telemetry/netflow_summary.json
```

### How it works

(`sed -i` and `s/old/new/` are explained in “The script can’t find my router”.)

- Adding `g` at the end (`'s/"octets"/"bytes"/g'`) tells `sed` to replace every match on each line, not just the first.
- Keeping the double quotes around `"octets"` and `"bytes"` ensures you rename only the JSON key name.

### What you should see

The command prints nothing when it succeeds, and your prompt returns.

### Why this matters

Matching the field name that the report expects fixes the schema mismatch without changing any flow addresses, ports, or byte counts.

## Prove that it’s fixed

Print `/root/lab/telemetry/netflow_summary.json` again to confirm the key names changed cleanly.

On AUTO_WS:

```
cat /root/lab/telemetry/netflow_summary.json
```

### What you should see

```text
{
  "flows": [
    {"src": "10.160.20.100", "dst": "198.51.100.100", "dport": 443, "bytes": 504000},
    {"src": "10.160.20.101", "dst": "198.51.100.100", "dport": 443, "bytes": 487000}
  ]
}
```

Both entries now use `"bytes"`, and the counts (`504000` and `487000`) and other fields are unchanged.

### Why this matters

The file is still valid JSON and now supplies the exact `"bytes"` key the report looks for.
