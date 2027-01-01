# “The router refuses my API requests”

## See the problem for yourself

Check that `AUTO_WS` can reach `EDGE1` (`10.160.99.1`) over the network, and then test HTTPS port `443` used by RESTCONF.

On AUTO_WS:

```
ping -c 2 10.160.99.1
nc -zvv -w 3 10.160.99.1 443; echo exit=$?
```

### What you should see

(`ping -c` is explained in “I can print, but no websites open”, and `nc -zvv -w 3 ...; echo exit=$?` in “Logging in to AUTO_R1 works, but my tool can’t connect”.)

```text
/ # ping -c 2 10.160.99.1
PING 10.160.99.1 (10.160.99.1): 56 data bytes
64 bytes from 10.160.99.1: seq=0 ttl=255 time=1.460 ms
64 bytes from 10.160.99.1: seq=1 ttl=255 time=1.458 ms

--- 10.160.99.1 ping statistics ---
2 packets transmitted, 2 packets received, 0% packet loss
round-trip min/avg/max = 1.458/1.459/1.460 ms
/ # nc -zvv -w 3 10.160.99.1 443; echo exit=$?
nc: 10.160.99.1 (10.160.99.1:443): Connection refused
sent 0, rcvd 0
exit=1
```

Both pings succeed (`0% packet loss`), but port `443` returns `Connection refused` (`exit=1`).

### Why this matters

`EDGE1` answers pings, so routing and cabling are fine. RESTCONF runs over HTTPS on port `443` (as covered in “What RESTCONF and NETCONF do”), and nothing is answering on that port.

## Find where the fault is

Check whether the secure web server is enabled on `EDGE1`.

On EDGE1:

```
show running-config | include hostname|secure-server
```

### How it works

Filtering for `secure-server` shows the router’s HTTPS server setting, which RESTCONF needs beneath it. Including `hostname` confirms the command returned output.

### What you should see

```text
EDGE1#show running-config | include hostname|secure-server
hostname EDGE1
no ip http secure-server
```

`no ip http secure-server` means the HTTPS server is turned off.

### Why this matters

Even when `restconf` is configured, no API request can connect on TCP port `443` while the HTTPS server is disabled.

## Make the fix

Turn on the HTTPS server on `EDGE1`. Wait about 60 seconds after `end` so the router starts listening on port `443`.

On EDGE1:

```
configure terminal
ip http secure-server
end
<!-- wait 60 -->
```

### How it works

`ip http secure-server` enables IOS XE’s HTTPS server on TCP port `443`, replacing `no ip http secure-server`.

### What you should see

```text
EDGE1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
EDGE1(config)#ip http secure-server
EDGE1(config)#end
```

The prompt returns to `EDGE1#`.

### Why this matters

You only changed the missing HTTPS layer, leaving the rest of the router’s configuration intact.

## Prove that it's fixed

Repeat the ping and port `443` test from `AUTO_WS`.

On AUTO_WS:

```
ping -c 2 10.160.99.1
nc -zvv -w 3 10.160.99.1 443; echo exit=$?
```

### What you should see

```text
/ # ping -c 2 10.160.99.1
PING 10.160.99.1 (10.160.99.1): 56 data bytes
64 bytes from 10.160.99.1: seq=0 ttl=255 time=1.465 ms
64 bytes from 10.160.99.1: seq=1 ttl=255 time=1.472 ms

--- 10.160.99.1 ping statistics ---
2 packets transmitted, 2 packets received, 0% packet loss
round-trip min/avg/max = 1.465/1.468/1.472 ms
/ # nc -zvv -w 3 10.160.99.1 443; echo exit=$?
10.160.99.1 (10.160.99.1:443) open
sent 0, rcvd 0
exit=0
```

Compare the two results:

- Both pings still succeed (`0% packet loss`).
- Port `443` now says `open` and `exit=0`.

### Why this matters

`AUTO_WS` can now open HTTPS port `443` on `EDGE1`, proving the disabled HTTPS server was the reason RESTCONF requests were refused.
