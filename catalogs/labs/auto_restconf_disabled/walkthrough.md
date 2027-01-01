# “I can reach the device, but my tool can’t use it”

## See the problem for yourself

First check that `AUTOMATION_WS` can reach `AUTO_R1` over the network.

On AUTOMATION_WS:

```
ping -c 2 10.90.100.1
```

### What you should see

```text
PING 10.90.100.1 (10.90.100.1): 56 data bytes
64 bytes from 10.90.100.1: seq=0 ttl=255 time=1.220 ms
64 bytes from 10.90.100.1: seq=1 ttl=255 time=1.348 ms

--- 10.90.100.1 ping statistics ---
2 packets transmitted, 2 packets received, 0% packet loss
round-trip min/avg/max = 1.220/1.284/1.348 ms
```

Both replies came back with 0% loss. (How to read `ping` is explained in “I can print, but no websites open”.)

### Why this matters

Basic IP reachability works, so the cable, addressing, and routing between `AUTOMATION_WS` and `AUTO_R1` are not the fault. The problem is on the router’s API service.

## Find where the fault is

Check whether RESTCONF is turned on in `AUTO_R1`’s running configuration.

On AUTO_R1:

```
show running-config | include hostname|restconf
```

### What you should see

```text
hostname AUTO_R1
```

(`| include` is explained in “Which router is this switch connected to?”, and `|` meaning “or” in a filter is explained in “My PC is plugged in, but nothing loads”.)

Only `hostname AUTO_R1` appears—there is no `restconf` line, so RESTCONF is turned off.

### Why this matters

A router can answer `ping` and still refuse RESTCONF requests if the RESTCONF service itself is not enabled. (What RESTCONF requires on IOS XE is explained in “What RESTCONF and NETCONF do”.)

## Make the fix

Turn on RESTCONF in global configuration mode on `AUTO_R1`. Wait about 60 seconds before you check, so the RESTCONF service has time to come up.

On AUTO_R1:

```
configure terminal
restconf
end
<!-- wait 60 -->
```

### How it works

(Configuration mode and `end` are explained in “I can’t reach the shared folder on the other side”.)

- `restconf` enables the RESTCONF API service on an IOS XE router so it answers HTTPS API requests under `/restconf`.

### What you should see

The prompt returns to `AUTO_R1#`. Wait about 60 seconds before running the next step.

### Why this matters

Enabling `restconf` is the one missing setting needed for `AUTO_R1` to serve RESTCONF calls over its HTTPS server.

## Prove that it’s fixed

Confirm `AUTO_R1` still answers `ping`, then run the RESTCONF request script and read the HTTP status line it prints first.

On AUTOMATION_WS:

```
ping -c 2 10.90.100.1
python3 /root/lab/restconf_get.py | head -1
```

### How it works

- `restconf_get.py` sends a RESTCONF `GET` request to `AUTO_R1` and prints the HTTP status code on the first line, followed by the response body.
- `| head -1` keeps only the first line of output—here, just the HTTP status code. (HTTP status codes such as `200` are explained in “What RESTCONF and NETCONF do”.)

### What you should see

```text
PING 10.90.100.1 (10.90.100.1): 56 data bytes
64 bytes from 10.90.100.1: seq=0 ttl=255 time=2.162 ms
64 bytes from 10.90.100.1: seq=1 ttl=255 time=1.391 ms

--- 10.90.100.1 ping statistics ---
2 packets transmitted, 2 packets received, 0% packet loss
round-trip min/avg/max = 1.391/1.776/2.162 ms
```

And from `python3 /root/lab/restconf_get.py | head -1`:

```text
200
```

`200` means `AUTO_R1` accepted and answered the RESTCONF request. (Your ping times in milliseconds will vary.)

### Why this matters

Testing with the real RESTCONF script proves that the API service is running and answering requests, not just that the command was accepted.
