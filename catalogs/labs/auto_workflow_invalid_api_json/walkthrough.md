# Why can’t our tools load the saved device list?

## See the parser error

Check `/root/lab/api/devices.json` on `AUTO_WS` with Python’s JSON checker so you can see exactly why tools cannot load it.

On AUTO_WS:

```
python3 -m json.tool /root/lab/api/devices.json
```

### How it works

(JSON objects, arrays, and trailing commas are explained in the lesson *How to read JSON and YANG*.)

- `python3 -m json.tool <file>` checks whether `<file>` is valid JSON. The `-m` flag tells Python to run a built-in module by name instead of a script file.
- If the file is valid, `json.tool` prints it formatted cleanly. If it is broken, `json.tool` prints an error pointing to the line and column where reading stopped.

### What you should see

```text
Illegal trailing comma before end of array: line 3 column 73 (char 89)
```

Python stopped at line 3, column 73 because there is an extra comma after the last item in the JSON array, right before the closing `]`.

### Why this matters

One extra comma makes the whole file unreadable, so every script or tool that reads `devices.json` fails before it can start.

## Remove the trailing comma

Remove the comma at the end of the line that closes the last device entry in `/root/lab/api/devices.json`.

On AUTO_WS:

```
sed -i 's/},$/}/' /root/lab/api/devices.json
```

### How it works

(`sed -i` is explained in “The script can’t find my router”.)

- In the search pattern `},$`, the `$` matches only at the end of a line. So `s/},$/}/` removes the comma only where a line ends with `},`, turning it into `}`.

### What you should see

The command prints nothing when it succeeds, and your `/ #` prompt returns.

### Why this matters

Removing the single trailing comma fixes the file’s syntax without changing any device data.

## Prove that it’s fixed

Run Python’s JSON checker on `/root/lab/api/devices.json` again to confirm the file now parses cleanly.

On AUTO_WS:

```
python3 -m json.tool /root/lab/api/devices.json
```

### What you should see

```text
{
    "devices": [
        {
            "hostname": "EDGE1",
            "mgmt_ip": "10.160.99.1",
            "platform": "iosxe"
        }
    ]
}
```

The error is gone, and `json.tool` prints the formatted `"devices"` array with the `EDGE1` entry (`"hostname"`, `"mgmt_ip"`, and `"platform"`).

### Why this matters

Valid JSON confirms that automation tools can load `devices.json` again without syntax errors.
