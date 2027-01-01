# “I can reach CORE1, but it won’t let me log in”

## See that PC1 can reach CORE1 but cannot log in

Ping `CORE1` (`10.255.1.1`) and test TCP port `23` (Telnet) from both `PC1` and `PC2`.

On PC1:

```
ping -c 4 10.255.1.1
nc -vz -w 3 10.255.1.1 23
```

On PC2:

```
ping -c 4 10.255.1.1
nc -vz -w 3 10.255.1.1 23
```

### What you should see

(`ping` and `-c` are explained in “I can print, but no websites open”, and `nc -vz -w 3` in “Traffic from our server is being stopped on the wrong side”.)

From `PC1` (times and loss during address learning will differ):

```text
PING 10.255.1.1 (10.255.1.1): 56 data bytes
64 bytes from 10.255.1.1: seq=2 ttl=254 time=5.389 ms
64 bytes from 10.255.1.1: seq=3 ttl=254 time=5.562 ms

--- 10.255.1.1 ping statistics ---
4 packets transmitted, 2 packets received, 50% packet loss
round-trip min/avg/max = 5.389/5.475/5.562 ms
```

On `PC1`, `nc -vz -w 3 10.255.1.1 23` prints nothing (empty output).

From `PC2`:

```text
PING 10.255.1.1 (10.255.1.1): 56 data bytes
64 bytes from 10.255.1.1: seq=2 ttl=254 time=4.896 ms
64 bytes from 10.255.1.1: seq=3 ttl=254 time=5.209 ms

--- 10.255.1.1 ping statistics ---
4 packets transmitted, 2 packets received, 50% packet loss
round-trip min/avg/max = 4.896/5.052/5.209 ms
```

From `PC2` `nc`:

```text
10.255.1.1 (10.255.1.1:23) open
```

(Losing the first ping replies while devices learn each other’s hardware addresses is normal.) Both PCs reach `10.255.1.1`, yet port `23` is `open` only from `PC2`.

### Why this matters

Successful pings from both PCs show routing works; because `PC2` can open port `23` while `PC1` gets no response, something on `CORE1` is filtering `PC1`’s login attempts.

## Look at what guards the login lines

Inspect `CORE1`’s VTY configuration and access lists, then check `PC1`’s IP address.

On CORE1:

```
show running-config | section line vty
show access-lists
```

On PC1:

```
ip addr show eth0
```

### What you should see

(`access-class` is explained in “Allow logins to EDGE_R only from the management network”, `| section` in “This router isn’t talking to its neighbor”, `show access-lists` in “I can reach the router, but not the internet”, and `ip addr show` in “I can print, but no websites open”.)

From `show running-config | section line vty` on `CORE1`:

```text
line vty 0 4
 access-class 10 in
 login local
 transport input telnet ssh
```

From `show access-lists` on `CORE1` (match counts will differ):

```text
Standard IP access list 10
    10 deny   10.10.10.0, wildcard bits 0.0.0.255 (1 match)
    20 permit any (2 matches)
```

From `ip addr show eth0` on `PC1` (interface index, hardware address, and IPv6 link-local address will differ):

```text
5612: eth0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc fq_codel state UNKNOWN qlen 1000
    link/ether 02:42:0a:8e:6a:00 brd ff:ff:ff:ff:ff:ff
    inet 10.10.10.101/24 scope global eth0
       valid_lft forever preferred_lft forever
    inet6 fe80::42:aff:fe8e:6a00/64 scope link 
       valid_lft forever preferred_lft forever
```

`PC1` has `10.10.10.101/24`, which matches sequence `10` in ACL `10` (`deny 10.10.10.0, wildcard bits 0.0.0.255`) before reaching `20 permit any`.

### Why this matters

Because `access-class 10 in` filters every incoming VTY connection in rule order, `CORE1` blocks `PC1`’s subnet before asking for a username or password.

## Remove the access list that shuts PC1 out

Detach ACL `10` from `line vty 0 4` and delete ACL `10`. Wait about 30 seconds after `end` before testing.

On CORE1:

```
configure terminal
line vty 0 4
no access-class 10 in
exit
no access-list 10
end
<!-- wait 30 -->
```

### How it works

(`line vty 0 4` and `exit` are explained in “I can’t log in to the router over SSH” and “I can’t reach the internet from the LAN”.)

- `no access-class 10 in` removes the filter from the VTY lines first.
- `exit` returns to global configuration, and `no access-list 10` deletes the unused standard access list.

(In a live network you would normally replace the wrong `deny` with a `permit` for the admin subnet instead of leaving VTY lines unrestricted; this lab’s fix removes the blocking access class and list.)

### What you should see

Expect the prompt to return to `CORE1#` (not captured after `end` in the recording). Wait about 30 seconds before testing.

### Why this matters

Removing `access-class 10 in` and ACL `10` stops `CORE1` from rejecting `PC1`’s subnet on its VTY lines.

## Prove that it is fixed

Retry TCP port `23` from `PC1`, then confirm the VTY lines and access lists on `CORE1`.

On PC1:

```
nc -vz -w 3 10.255.1.1 23
```

On CORE1:

```
show running-config | section line vty
show access-lists
```

### What you should see

From `PC1`:

```text
10.255.1.1 (10.255.1.1:23) open
```

Before the next command on `CORE1`, `%SYS-5-CONFIG_I` may appear by itself (timestamp will differ):

```text
*Jan  1 01:52:28.035: %SYS-5-CONFIG_I: Configured from console by console
CORE1#
```

From `show running-config | section line vty` on `CORE1`:

```text
line vty 0 4
 login local
 transport input telnet ssh
```

`show access-lists` returns empty output because ACL `10` has been deleted.

### Why this matters

`PC1` can now reach port `23` on `CORE1`, and neither `access-class 10 in` nor ACL `10` remains in the configuration.
