# Why did the server find nothing for that request?

## See the problem for yourself

Run the RESTCONF request script on `AUTOMATION_WS` and read the HTTP status line and error body.

On AUTOMATION_WS:

```
python3 /root/lab/restconf_get.py
```

### What you should see

```text
404
{
  "errors": {
    "error": [
      {
        "error-message": "uri keypath not found",
        "error-tag": "invalid-value",
        "error-type": "application"
      }
    ]
  }
}
```

- The first line, `404`, is the HTTP status code (`404 Not Found`). It tells you the router answered and accepted your login, but nothing exists at the requested path. (HTTP status codes are explained in “What RESTCONF and NETCONF do”.)
- `"error-message": "uri keypath not found"` says the RESTCONF path did not match any node in the router’s YANG model. `"error-tag": "invalid-value"` and `"error-type": "application"` confirm the problem is the path value inside the request, not authentication or transport.

### Why this matters

Seeing `404` and `"uri keypath not found"` immediately rules out network reachability, HTTPS, and login errors, so you can go straight to checking the request path.

## Read the requested path part by part

Print `/root/lab/restconf.json` on `AUTOMATION_WS` and read the `"path"` value carefully.

On AUTOMATION_WS:

```
cat /root/lab/restconf.json
```

### What you should see

```text
{
  "router": "10.90.100.1",
  "path": "/restconf/data/Cisco-IOS-XE-native:native/interfacez",
  "user": "admin",
  "password": "admin"
}
```

Look at the end of `"path"`: it says `interfacez` with a `z` instead of `interface`. In RESTCONF, every name in the path must match the YANG model spelling exactly.

### Why this matters

API servers do not guess close spellings. One wrong letter at the end of a container name makes the whole request return `404`.

## Fix the last part of the path

Change `native:native/interfacez` to `native:native/interface` in `/root/lab/restconf.json`.

On AUTOMATION_WS:

```
sed -i 's#native:native/interfacez#native:native/interface#' /root/lab/restconf.json
```

### How it works

(`sed -i` is explained in “The script can’t find my router”.)

- Here, `#` is used instead of `/` to separate the search and replacement text (`s#old#new#`), because the text itself contains a `/` (`native:native/interface`).

### What you should see

The command prints nothing when it succeeds, and your prompt returns.

### Why this matters

Fixing the one misspelled segment leaves the rest of the request file untouched.

## Prove that it’s fixed

Send the RESTCONF request again.

On AUTOMATION_WS:

```
python3 /root/lab/restconf_get.py
```

### What you should see

Here is the start of the output (the remaining `GigabitEthernet` entries and `Loopback` `0` follow):

```text
200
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
        },
        "mop": {
          "enabled": false,
          "sysid": false
        },
        "Cisco-IOS-XE-ethernet:negotiation": {
          "auto": true
        }
      },
      {
        "name": "2",
        "description": "management/API LAN",
        "ip": {
          "address": {
            "primary": {
              "address": "10.90.100.1",
              "mask": "255.255.255.0"
            }
          }
        },
        "mop": {
          "enabled": false,
          "sysid": false
        },
        "Cisco-IOS-XE-ethernet:negotiation": {
          "auto": true
        }
      },
```

The status changed from `404` to `200`, and `AUTO_R1` returned the interface data from its `Cisco-IOS-XE-native:interface` container. (Reading that JSON payload in detail is covered in “Find the address of the interface you were asked about”.)

### Why this matters

Rerunning the same script proves the typo in the endpoint path was the only cause of the `404`.
