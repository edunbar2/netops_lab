# Find the address of the interface you were asked about

## Read the saved RESTCONF payload

Nothing is broken in this lab. It only reads a saved JSON file on `AUTOMATION_WS` and does not log into or change `AUTO_R1`. Print `/root/lab/restconf_response.json` to see the interface entries it holds.

On AUTOMATION_WS:

```
cat /root/lab/restconf_response.json
```

### How it works

(`cat` is explained in “The Wi-Fi keeps rejecting my laptop”. JSON objects, arrays, and YANG containers, lists, keys, and leafs are explained in “How to read JSON and YANG”, and RESTCONF is explained in “What RESTCONF and NETCONF do”.)

- In `"Cisco-IOS-XE-native:interface"`, the text before the colon (`Cisco-IOS-XE-native`) is the YANG module name. That prefix tells you which model defines the container—here, Cisco’s native IOS XE model rather than an open standard model.
- Under that container, `"GigabitEthernet"` is a list of interface objects. Each entry uses just the interface number for `"name"` (`"1"` or `"2"`), not the full name (`GigabitEthernet1` or `GigabitEthernet2`).
- Each interface’s IPv4 settings sit inside nested objects (`"ip"` → `"address"` → `"primary"`), and all of those inner braces stay inside that interface’s own outer `{ }`.

### What you should see

```text
{
  "Cisco-IOS-XE-native:interface": {
    "GigabitEthernet": [
      {
        "name": "1",
        "description": "to R2",
        "ip": {
          "address": {
            "primary": {
              "address": "10.90.12.1",
              "mask": "255.255.255.252"
            }
          }
        }
      },
      {
        "name": "2",
        "description": "management",
        "ip": {
          "address": {
            "primary": {
              "address": "10.90.100.1",
              "mask": "255.255.255.0"
            }
          }
        }
      }
    ]
  }
}
```

Read the square brackets `[ ]` under `"GigabitEthernet"` one interface object at a time, and check `"description"` before you read `"address"`:

- The first entry has `"name": "1"` and `"description": "to R2"`. Its `"address"` is `"10.90.12.1"` with `"mask": "255.255.255.252"`. That is the link to `R2`, not the management interface.
- The second entry has `"name": "2"` and `"description": "management"`. Staying inside that same outer `{ }`, follow `"ip"` → `"address"` → `"primary"` to find `"address": "10.90.100.1"` and `"mask": "255.255.255.0"`.

So the management interface is `GigabitEthernet2`, and its IP address is **`10.90.100.1`** (mask `255.255.255.0`).

### Why this matters

Every item in a RESTCONF interface list repeats the exact same nested field names (`ip`, `address`, `primary`, `address`). Matching `"description"` first and following the braces inside that one object keeps you—and your automation scripts—from pulling the wrong interface’s address, such as `10.90.12.1` instead of `10.90.100.1`.
