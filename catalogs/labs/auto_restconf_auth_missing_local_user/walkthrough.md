# “My tool’s admin login is refused every time”

## See the problem for yourself

First check that `AUTOMATION_WS` can reach `AUTO_R1` over the network.

On AUTOMATION_WS:

```
ping -c 2 10.90.100.1
```

### What you should see

```text
PING 10.90.100.1 (10.90.100.1): 56 data bytes
64 bytes from 10.90.100.1: seq=0 ttl=255 time=1.428 ms
64 bytes from 10.90.100.1: seq=1 ttl=255 time=1.531 ms

--- 10.90.100.1 ping statistics ---
2 packets transmitted, 2 packets received, 0% packet loss
round-trip min/avg/max = 1.428/1.479/1.531 ms
```

Both replies came back with 0% loss. (How to read `ping` is explained in “I can print, but no websites open”.)

### Why this matters

Reachability is working, so the login failure is an account problem on `AUTO_R1`, not a network fault.

## Find where the fault is

Check whether `AUTO_R1` has a local user account configured.

On AUTO_R1:

```
show running-config | include hostname|username
```

### What you should see

```text
hostname AUTO_R1
```

(`| include` is explained in “Which router is this switch connected to?”, and `|` meaning “or” in a filter is explained in “My PC is plugged in, but nothing loads”.)

Only `hostname AUTO_R1` appears—there is no `username` line, so the local `admin` account is missing.

### Why this matters

When the router uses local authentication for HTTPS and RESTCONF, it looks up the user name and password in its own running configuration. Without a local `admin` account, every login using `admin` fails.

## Make the fix

Add the local `admin` account with privilege level 15 and password `admin` on `AUTO_R1`. Wait about 60 seconds before you check, so the router settles.

On AUTO_R1:

```
configure terminal
username admin privilege 15 secret admin
end
<!-- wait 60 -->
```

### How it works

(`username ... privilege 15 secret` is explained in “My login doesn’t work on the router”.)

Here, the same privilege-15 local account is what RESTCONF checks when an automation script logs in over HTTPS.

### What you should see

The prompt returns to `AUTO_R1#`. Wait about 60 seconds before running the next step.

### Why this matters

Adding the missing privilege-15 account restores the credentials that the API expects without changing anything else on the router.

## Prove that it’s fixed

Confirm `AUTO_R1` still answers `ping`, then send the RESTCONF request and check the HTTP status line.

On AUTOMATION_WS:

```
ping -c 2 10.90.100.1
python3 /root/lab/restconf_get.py | head -1
```

### What you should see

```text
PING 10.90.100.1 (10.90.100.1): 56 data bytes
64 bytes from 10.90.100.1: seq=0 ttl=255 time=1.992 ms
64 bytes from 10.90.100.1: seq=1 ttl=255 time=1.205 ms

--- 10.90.100.1 ping statistics ---
2 packets transmitted, 2 packets received, 0% packet loss
round-trip min/avg/max = 1.205/1.598/1.992 ms
```

And from `python3 /root/lab/restconf_get.py | head -1`:

```text
200
```

(`| head -1` is explained in “I can reach the device, but my tool can’t use it”.)

`200` confirms the `admin` login is now accepted by RESTCONF. (Your ping times in milliseconds will vary.)

### Why this matters

A `200` response from the real API script proves the local user fixed the authentication failure end to end.
