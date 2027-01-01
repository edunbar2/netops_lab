# “The script runs, but the fields it prints don’t look right”

## See the wrong fields

Run the parser script on `AUTOMATION_WS` to see what it prints right now.

On AUTOMATION_WS:

```
python3 /root/lab/parse_interfaces.py
```

### How it works

- `python3 <script.py>` runs a Python script file and prints whatever the script outputs.
- This script reads a saved copy of `show ip interface brief` and prints four comma-separated fields per interface: interface name, IP address, status, and protocol.

### What you should see

```text
GigabitEthernet1,10.90.12.1,manual,up
GigabitEthernet2,10.90.100.1,manual,up
Loopback0,10.90.1.1,manual,up
```

The third field says `manual` instead of `up`. `show ip interface brief` has six columns (`Interface`, `IP-Address`, `OK?`, `Method`, `Status`, `Protocol`), and Python counts list items from `0`:

- `parts[0]` is `Interface` (`GigabitEthernet1`)
- `parts[1]` is `IP-Address` (`10.90.12.1`)
- `parts[2]` is `OK?` (`YES`)
- `parts[3]` is `Method` (`manual`)
- `parts[4]` is `Status` (`up`)
- `parts[5]` is `Protocol` (`up`)

The script used `parts[3]` and `parts[4]`, so it printed `Method` and `Status` instead of `Status` and `Protocol`.

### Why this matters

A script that exits without an error can still give you wrong answers. Looking closely at the printed fields catches an off-by-one mistake before other tools act on bad data.

## Take the last two columns

Update `/root/lab/parse_interfaces.py` so it reads the final two columns (`parts[-2]` and `parts[-1]`) instead of `parts[3]` and `parts[4]`.

On AUTOMATION_WS:

```
sed -i 's/parts\[3\], parts\[4\]/parts[-2], parts[-1]/' /root/lab/parse_interfaces.py
```

### How it works

(`sed -i` is explained in “The script can’t find my router”.)

- In Python, negative numbers count backwards from the end of a list: `-1` is the last item (`Protocol`), and `-2` is the second-to-last item (`Status`).
- In `sed`, square brackets `[` and `]` have special meaning, so `\[` and `\]` tell `sed` to match the literal brackets in `parts[3], parts[4]`.

### What you should see

The command prints nothing when it succeeds, and your prompt returns.

### Why this matters

Counting from the end makes the parser pick `Status` and `Protocol` reliably instead of grabbing the `Method` column.

## Prove that it’s fixed

Run the parser script again to check its output.

On AUTOMATION_WS:

```
python3 /root/lab/parse_interfaces.py
```

### What you should see

```text
GigabitEthernet1,10.90.12.1,up,up
GigabitEthernet2,10.90.100.1,up,up
Loopback0,10.90.1.1,up,up
```

Every interface now prints its name, IP address, status (`up`), and protocol (`up`).

### Why this matters

Rerunning the exact script that printed wrong values confirms the change fixed the fields for every line in the file.
