# What does the number in the saved answer tell you?

## See the problem for yourself

Run the RESTCONF request script on `AUTOMATION_WS` and read both the HTTP status line and the JSON body it prints.

On AUTOMATION_WS:

```
python3 /root/lab/restconf_get.py
```

### What you should see

```text
401
{
  "errors": {
    "error": [
      {
        "error-tag": "access-denied",
        "error-type": "protocol"
      }
    ]
  }
}
```

- The first line, `401`, is the HTTP status code (`401 Unauthorized`). It tells you the router was reached, but rejected the login. (HTTP status codes are explained in “What RESTCONF and NETCONF do”.)
- In the JSON body, `"error-tag": "access-denied"` and `"error-type": "protocol"` confirm the request was refused during authentication, not because of a bad path or unreachable router.

### Why this matters

Reading the status code first tells you straight away where to look: credentials and authentication settings, not IP routing or the URL path.

## Compare the request with the router

Read `/root/lab/restconf.json` on `AUTOMATION_WS`, and check the local user and HTTP settings on `AUTO_R1`.

On AUTOMATION_WS:

```
cat /root/lab/restconf.json
```

On AUTO_R1:

```
show running-config | include username|ip http
```

### How it works

(`cat` is explained in “The Wi-Fi keeps rejecting my laptop”.)

- `ip http authentication local` tells the router’s web/RESTCONF server to check accounts stored in its own `username` lines.
- `ip http secure-server` is the HTTPS server that carries RESTCONF.
- `secret 9` stores a one-way hash of the password rather than the plain password, so you cannot read the password back from the router’s config.

### What you should see

From `AUTOMATION_WS`:

```text
{
  "router": "10.90.100.1",
  "path": "/restconf/data/Cisco-IOS-XE-native:native/hostname",
  "user": "admin",
  "password": "wrong-password"
}
```

From `AUTO_R1`:

```text
username admin privilege 15 secret 9 $9$o9rkTrvVLxtIHk$HzdENwkGiUTxs.BkaqTg3EGN8Dtq3PRNvLpgCDJ6z2M
ip http server
ip http authentication local
ip http secure-server
```

`AUTO_R1` does have a privilege-15 local user named `admin` and has HTTPS with local authentication enabled. (The `secret 9` hash string differs on each router because it is salted when saved.) In `/root/lab/restconf.json`, `"password"` is set to `"wrong-password"` instead of the lab login password (`"admin"`).

### Why this matters

Checking both sides rules out a missing user or disabled HTTPS server on the router and pinpoints the bad password in the request file.

## Use the admin login that the router has

Replace `wrong-password` with `admin` in `/root/lab/restconf.json`.

On AUTOMATION_WS:

```
sed -i 's/wrong-password/admin/' /root/lab/restconf.json
```

### What you should see

The command prints nothing when it succeeds, and your prompt returns. (`sed -i` is explained in “The script can’t find my router”.)

### Why this matters

Updating the password in the request file fixes the mismatch without changing the router’s configuration.

## Prove that it’s fixed

Send the RESTCONF request again.

On AUTOMATION_WS:

```
python3 /root/lab/restconf_get.py
```

### What you should see

```text
200
{
  "Cisco-IOS-XE-native:hostname": "AUTO_R1"
}
```

The status changed from `401` to `200`, and `AUTO_R1` returned its hostname in JSON.

### Why this matters

Running the same request again proves the wrong password was the only cause of the `401` response.
