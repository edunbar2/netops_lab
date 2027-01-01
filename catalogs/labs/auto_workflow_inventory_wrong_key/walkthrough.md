# “The inventory job fails reading device addresses”

## See the crash

Run `/root/lab/scripts/build_inventory.py` on `AUTO_WS` to see the error it hits.

On AUTO_WS:

```
python3 /root/lab/scripts/build_inventory.py
```

### How it works

(Ansible inventories and `ansible_host` are explained in “The script can’t find my router”, and exact JSON key matching in the lesson *How to read JSON and YANG*.)

- `python3 <script>` runs a Python script file directly (unlike `-m`, which runs a built-in module).
- When a Python script stops with a `Traceback`, read it from the bottom up: the last line names the error (`KeyError`), and the lines above show the exact file, line number, and expression (`~~~^^^^^^^^^^^^^^^^^`) that triggered it.
- A `KeyError` means the script asked a dictionary for a key name that is not present there.

### What you should see

```text
Traceback (most recent call last):
  File "/root/lab/scripts/build_inventory.py", line 6, in <module>
    print(f"{dev['hostname']} ansible_host={dev['management_ip']} platform={dev['platform']}")
                                            ~~~^^^^^^^^^^^^^^^^^
KeyError: 'management_ip'
```

On line 6, `dev['management_ip']` failed because the device entries in `devices.json` store the management address under `mgmt_ip`, not `management_ip`.

### Why this matters

The traceback points straight to the line and the exact mismatched key name so you do not have to guess what broke.

## Use the right key

Replace `management_ip` with `mgmt_ip` in `/root/lab/scripts/build_inventory.py`.

On AUTO_WS:

```
sed -i 's/management_ip/mgmt_ip/' /root/lab/scripts/build_inventory.py
```

### How it works

(`sed -i` is explained in “The script can’t find my router”.)

### What you should see

The command prints nothing when it succeeds, and your `/ #` prompt returns.

### Why this matters

Updating the script to match the existing key name fixes the lookup without changing the API data file that other tools expect.

## Prove that it’s fixed

Run `/root/lab/scripts/build_inventory.py` again to verify it prints the inventory cleanly.

On AUTO_WS:

```
python3 /root/lab/scripts/build_inventory.py
```

### What you should see

```text
EDGE1 ansible_host=10.160.99.1 platform=iosxe
DIST1 ansible_host=10.160.99.2 platform=ios
BR1 ansible_host=10.160.99.3 platform=ios
```

The script now prints all three devices (`EDGE1`, `DIST1`, and `BR1`) with each device’s management IP as `ansible_host` and its `platform`.

### Why this matters

A clean run with every device listed confirms the inventory script reads `devices.json` correctly from start to finish.
