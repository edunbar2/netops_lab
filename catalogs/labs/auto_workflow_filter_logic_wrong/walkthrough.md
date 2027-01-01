# “The script lists healthy links instead of down ones”

## See which interfaces the script reports

Run `/root/lab/scripts/find_down_interfaces.py` on `AUTO_WS` to see what it currently prints.

On AUTO_WS:

```
python3 /root/lab/scripts/find_down_interfaces.py
```

### What you should see

(`python3 <script>` is explained in “The inventory job fails reading device addresses”.)

```text
EDGE1 Ethernet0/0 up/up to DIST1
EDGE1 Ethernet0/1 up/up to INTERNET
DIST1 Ethernet0/0 up/up to EDGE1
```

Every line it prints is `up/up`—the healthy interfaces—instead of the broken ones.

### Why this matters

Seeing the wrong output first confirms the script runs without crashing, so the bug is in the filter logic that picks which interfaces to print.

## Report interfaces that are not up/up

Update the filter condition in `/root/lab/scripts/find_down_interfaces.py` so it prints an interface whenever either `status` or `protocol` is not `up`.

On AUTO_WS:

```
sed -i "s/intf\['status'\] == 'up' and intf\['protocol'\] == 'up'/intf['status'] != 'up' or intf['protocol'] != 'up'/" /root/lab/scripts/find_down_interfaces.py
```

### How it works

(`sed -i` is explained in “The script can’t find my router”.)

- In Python, `==` checks whether two values are equal, and `and` requires both sides to be true. So `intf['status'] == 'up' and intf['protocol'] == 'up'` matches only healthy `up/up` links.
- To catch failed links instead, flip both checks: use `!=` (not equal to) and `or` (true as soon as either side fails). That way, `administratively down/down` and `up/down` are both reported.
- In `sed`’s search pattern on the left, `\[` and `\]` put a backslash before the square brackets so `sed` matches them as plain characters instead of special pattern syntax. On the replacement side on the right, plain `[` and `]` work as written.

### What you should see

The command prints nothing when it succeeds, and your `/ #` prompt returns.

### Why this matters

Fixing both the comparison operator and `and`/`or` is essential: changing only `==` to `!=` while keeping `and` would miss a link that is `up/down`, because one side is still `up`.

## Prove that it’s fixed

Run `/root/lab/scripts/find_down_interfaces.py` again to confirm it now prints only the non-`up/up` interfaces.

On AUTO_WS:

```
python3 /root/lab/scripts/find_down_interfaces.py
```

### What you should see

```text
DIST1 Ethernet0/1 administratively down/down unused
BR1 Ethernet0/0 up/down WAN circuit
```

Both failed interfaces now appear: `DIST1 Ethernet0/1` (`administratively down/down`) and `BR1 Ethernet0/0` (`up/down`). None of the `up/up` links are listed.

### Why this matters

Your script now flags both fully down links and half-up (`up/down`) links instead of flooding operators with healthy ones.
