# Why will the inventory file not load in the parser?

## See the parser error

Before you change anything, run Python’s JSON tool against `/root/lab/inventory.json` on `AUTOMATION_WS` so it tells you where parsing stops.

On AUTOMATION_WS:

```
python3 -m json.tool /root/lab/inventory.json
```

### How it works

(Trailing commas in JSON are explained in “How to read JSON and YANG”.)

- `python3 -m json.tool` runs Python’s built-in JSON checker and formatter against a file.
- If the file is valid JSON, it prints it back out neatly indented.
- If the file has a syntax error, it stops and prints the reason along with the line, column, and character offset (`char`).

### What you should see

```text
Illegal trailing comma before end of array: line 3 column 75 (char 91)
```

Python stopped at line 3, column 75 (the 91st character in the file) because there is a comma right after the last item in the `"devices"` array—just before the closing `]`.

### Why this matters

A single misplaced punctuation mark stops the whole JSON file from loading. Letting the parser point to the exact line and column saves you from hunting through the file by eye.

## Remove the trailing comma

Remove the comma after the closing `}` at the end of line 3 in `/root/lab/inventory.json`.

On AUTOMATION_WS:

```
sed -i 's/},$/}/' /root/lab/inventory.json
```

### How it works

(`sed -i` is explained in “The script can’t find my router”.)

- In `'s/},$/}/'`, the `$` matches the end of a line. So the pattern only matches `},` when nothing follows it on that line, and replaces it with `}`.

### What you should see

The command prints nothing when it succeeds, and your prompt returns.

### Why this matters

Fixing just that trailing comma leaves the rest of the inventory intact and makes the file valid JSON without rewriting anything else.

## Prove that it’s fixed

Run the same JSON check again to confirm the file now loads cleanly.

On AUTOMATION_WS:

```
python3 -m json.tool /root/lab/inventory.json
```

### What you should see

```text
{
    "devices": [
        {
            "hostname": "AUTO_R1",
            "mgmt_ip": "10.90.100.1",
            "platform": "iosxe"
        }
    ]
}
```

The tool prints the formatted JSON with no error, so `/root/lab/inventory.json` now parses cleanly and holds the entry for `AUTO_R1` (`10.90.100.1`, platform `iosxe`).

### Why this matters

Checking the file with the same tool that failed proves the exact error is gone and that automation scripts can read the inventory again.
