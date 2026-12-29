# “The script can’t find my router”

## Run the inventory script

Before you change anything, run the inventory script on `AUTO_WS` to see the error it prints.

On AUTO_WS:

```
sh /root/ccna/scripts/read_inventory.sh
```

### How it works

- `sh` runs a shell script—a small text file holding Linux commands to run in order.
- An **Ansible inventory** is a list of devices that Ansible reads so it knows which routers and switches to target and what settings to use for them (for example, `ansible_host` tells Ansible which IP address to connect to for a named device).
- This lab runs a shell script that prints one inventory line from a JSON file. It does **not** run Ansible itself.

### What you should see

```text
error: no field mgmt_ip in /root/ccna/api/device.json
```

The script stopped because it looked for a field named `mgmt_ip` in `/root/ccna/api/device.json` and did not find it.

### Why this matters

You now have a clear, failing run to repeat after your fix. The error names both the missing field and the file the script checked.

## Compare the script with the data

Read the JSON data file and the script side by side to see why the field name does not match.

On AUTO_WS:

```
cat /root/ccna/api/device.json
cat /root/ccna/scripts/read_inventory.sh
```

### How it works

(`cat` is explained in “The log server shows nothing from this router”, and JSON objects and name/value pairs are explained in “How programs talk to network devices”.)

- JSON field names are matched **letter for letter**, including uppercase and lowercase letters. `mgmt_ip` and `managementIp` are completely different names to a script.
- In `read_inventory.sh`, the `get` helper searches `device.json` for whichever field name you pass to it, and exits with an error if nothing matches.

### What you should see

From `/root/ccna/api/device.json`:

```text
{
  "hostname": "R1",
  "managementIp": "192.168.60.1",
  "platform": "ios",
  "interfaces": [
    {
      "name": "Ethernet0/0",
      "status": "up"
    }
  ]
}
```

From `/root/ccna/scripts/read_inventory.sh`:

```text
#!/bin/sh
# Prints one inventory line from the device data.
data=/root/ccna/api/device.json
get() {
  value=$(sed -n "s/.*\"$1\": *\"\([^\"]*\)\".*/\1/p" "$data" | head -n 1)
  if [ -z "$value" ]; then
    echo "error: no field $1 in $data" >&2
    exit 1
  fi
  echo "$value"
}
name=$(get hostname) || exit 1
address=$(get mgmt_ip) || exit 1
echo "$name ansible_host=$address"
```

- In `device.json`, the router’s address is stored under `"managementIp": "192.168.60.1"`.
- In `read_inventory.sh`, the line `address=$(get mgmt_ip) || exit 1` asks for `mgmt_ip` instead of `managementIp`.
- The `"hostname"` key matches `"R1"` in both files, so only the address key is wrong.

### Why this matters

Automation tools and scripts do not guess close matches. When a key name in data changes—or a script asks for the wrong one—the lookup fails right away.

## Use the right field name

Update `mgmt_ip` to `managementIp` in `/root/ccna/scripts/read_inventory.sh`.

On AUTO_WS:

```
sed -i 's/mgmt_ip/managementIp/' /root/ccna/scripts/read_inventory.sh
```

### How it works

- `sed` is a Linux tool that finds and edits text.
- `-i` changes the file in place (saving the edit directly into `read_inventory.sh`) instead of only printing the changed lines.
- `'s/mgmt_ip/managementIp/'` means substitute (`s`) the first match of `mgmt_ip` on each line with `managementIp`.

### What you should see

The command prints nothing when it succeeds, and your prompt returns.

### Why this matters

Fixing the one wrong key name in the script keeps `device.json` intact so nothing else that reads `managementIp` breaks.

## Prove that it's fixed

Run the inventory script again to check its output.

On AUTO_WS:

```
sh /root/ccna/scripts/read_inventory.sh
```

### What you should see

```text
R1 ansible_host=192.168.60.1
```

The script now reads both `"hostname"` (`R1`) and `"managementIp"` (`192.168.60.1`) from `device.json` and prints one inventory line in Ansible’s format, where `ansible_host` gives the address to connect to for `R1`.

### Why this matters

Running the script again confirms the fix worked end to end. In a real setup, you could then feed a complete inventory file to Ansible so it can connect to devices and run commands against them. (This lab only tests the script’s output; it does not run Ansible against `R1`.)
