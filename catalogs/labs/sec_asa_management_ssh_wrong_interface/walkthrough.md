# Allow admin logins only from the management network

## Check that the management PC reaches its gateway

Confirm `MGMT_PC` can ping its default gateway (`10.150.99.1`).

On MGMT_PC:

```
ping -c 4 10.150.99.1
```

### What you should see

(`ping` and `-c` are explained in “I can print, but no websites open”.)

```text
/ # ping -c 4 10.150.99.1
PING 10.150.99.1 (10.150.99.1): 56 data bytes
64 bytes from 10.150.99.1: seq=0 ttl=255 time=1.112 ms
64 bytes from 10.150.99.1: seq=1 ttl=255 time=1.105 ms
64 bytes from 10.150.99.1: seq=2 ttl=255 time=1.207 ms
64 bytes from 10.150.99.1: seq=3 ttl=255 time=1.346 ms

--- 10.150.99.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 1.105/1.192/1.346 ms
```

All four replies return (`0% packet loss`).

### Why this matters

This rules out a basic LAN problem on the management PC before you inspect the firewall.

## Check that the router reaches the firewall

Ping `ASAV1`’s inside address (`10.150.254.2`) from `EDGE_R`.

On EDGE_R:

```
ping 10.150.254.2
```

### What you should see

```text
EDGE_R#ping 10.150.254.2
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.150.254.2, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 4/6/8 ms
```

All five pings succeed (`5/5`).

### Why this matters

The link between `EDGE_R` and `ASAV1`’s `inside` interface is working.

## See the SSH rule on the firewall

List the SSH lines in `ASAV1`’s running configuration. These commands need privileged EXEC mode (a prompt ending in `#`).

On ASAV1:

```
show running-config | include ssh
```

### How it works

(`| include` is explained in “Which router is this switch connected to?”, and firewall management access in “How a firewall decides”.)

On a Cisco ASA, `ssh <network> <mask> <interface>` controls which addresses may open SSH **to the firewall itself**. This list is separate from normal interface access lists. `0.0.0.0 0.0.0.0` means “any IPv4 address”, and the ASA uses a normal subnet mask rather than a wildcard mask.

### What you should see

```text
ASAV1#show running-config | include ssh
aaa authentication ssh console LOCAL 
ssh stricthostkeycheck
ssh 0.0.0.0 0.0.0.0 outside
ssh 0.0.0.0 0.0.0.0 inside
ssh timeout 5
ssh key-exchange group dh-group1-sha1
```

Both `ssh 0.0.0.0 0.0.0.0 outside` and `ssh 0.0.0.0 0.0.0.0 inside` are present, so SSH is open to any address on both `outside` and `inside`.

### Why this matters

The untrusted `outside` interface should never accept administrative SSH logins from any IP address.

## Check that the management PC can open SSH to the firewall

Test TCP port `22` on `ASAV1`’s inside address (`10.150.254.2`) from `MGMT_PC`.

On MGMT_PC:

```
nc -vz -w 3 10.150.254.2 22 || echo closed
```

### How it works

(`nc -vz -w 3` is explained in “We blocked that traffic, but it still gets through”.)

`|| echo closed` prints `closed` only if `nc` fails to connect.

### What you should see

```text
/ # nc -vz -w 3 10.150.254.2 22 || echo closed
10.150.254.2 (10.150.254.2:22) open
```

Port `22` is `open` from `MGMT_PC`.

### Why this matters

You now have a working management baseline to confirm you don’t lock yourself out.

## Check that the outside client cannot open SSH to the firewall

Test TCP port `22` on `ASAV1`’s outside address (`203.0.113.2`) from `OUTSIDE_CLIENT`.

On OUTSIDE_CLIENT:

```
nc -vz -w 3 203.0.113.2 22 || echo closed
```

### What you should see

```text
/ # nc -vz -w 3 203.0.113.2 22 || echo closed
203.0.113.2 (203.0.113.2:22) open
```

Port `22` is `open` from `OUTSIDE_CLIENT` instead of `closed`.

### Why this matters

This proves the firewall currently accepts SSH connections from the untrusted `outside` network.

## Allow SSH from the management network on the inside interface

Remove the `outside` SSH rule and add the management subnet rule (`10.150.99.0 255.255.255.0`) on `inside`. Wait about 30 seconds after `end` before testing.

On ASAV1:

```
configure terminal
no ssh 0.0.0.0 0.0.0.0 outside
ssh 10.150.99.0 255.255.255.0 inside
end
<!-- wait 30 -->
```

### How it works

- `no ssh 0.0.0.0 0.0.0.0 outside` removes SSH access on the `outside` interface. That is the line that stops outside connections.
- `ssh 10.150.99.0 255.255.255.0 inside` adds an explicit rule for the management subnet on `inside`. It does **not** remove `ssh 0.0.0.0 0.0.0.0 inside`, which stays in the configuration.

### What you should see

```text
ASAV1#configure terminal
ASAV1(config)#no ssh 0.0.0.0 0.0.0.0 outside
ASAV1(config)#ssh 10.150.99.0 255.255.255.0 inside
ASAV1(config)#end
```

The prompt returns to `ASAV1#`.

### Why this matters

Removing `ssh 0.0.0.0 0.0.0.0 outside` closes the outside exposure immediately. Note that because `ssh 0.0.0.0 0.0.0.0 inside` remains configured, SSH on `inside` is still permitted from any address on `inside` rather than only from `10.150.99.0/24`.

## Prove that it's fixed

Check the SSH lines on `ASAV1`, then repeat both port `22` tests from `MGMT_PC` and `OUTSIDE_CLIENT`.

On ASAV1:

```
show running-config | include ssh
```

On MGMT_PC:

```
nc -vz -w 3 10.150.254.2 22 || echo closed
```

On OUTSIDE_CLIENT:

```
nc -vz -w 3 203.0.113.2 22 || echo closed
```

### What you should see

From `ASAV1`:

```text
ASAV1#show running-config | include ssh
aaa authentication ssh console LOCAL 
ssh stricthostkeycheck
ssh 0.0.0.0 0.0.0.0 inside
ssh 10.150.99.0 255.255.255.0 inside
ssh timeout 5
ssh key-exchange group dh-group1-sha1
```

From `MGMT_PC`:

```text
/ # nc -vz -w 3 10.150.254.2 22 || echo closed
10.150.254.2 (10.150.254.2:22) open
```

From `OUTSIDE_CLIENT`:

```text
/ # nc -vz -w 3 203.0.113.2 22 || echo closed
nc: 203.0.113.2 (203.0.113.2:22): Operation timed out
closed
```

- `ssh 0.0.0.0 0.0.0.0 outside` is gone from `ASAV1`, while `ssh 0.0.0.0 0.0.0.0 inside` remains alongside `ssh 10.150.99.0 255.255.255.0 inside`.
- `MGMT_PC` still connects to TCP port `22` (`open`).
- `OUTSIDE_CLIENT` now gets `Operation timed out` and prints `closed`.

### Why this matters

Removing `ssh 0.0.0.0 0.0.0.0 outside` blocked external SSH access to `ASAV1` without breaking SSH from `MGMT_PC`. Keep in mind that `ssh 0.0.0.0 0.0.0.0 inside` is still in place, so inside SSH is not restricted exclusively to `10.150.99.0/24`.
