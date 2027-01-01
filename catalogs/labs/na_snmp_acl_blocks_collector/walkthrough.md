# “Our monitoring tool can reach the core but gets no answers”

## See the ACL that guards SNMP

Check which access list is attached to `R1`’s SNMP community and inspect its entries.

On R1:

```
show access-lists 70
show snmp community
```

### How it works

(SNMP communities and the attached access list are explained in “The monitoring page says the router is down” and “Our monitoring tool asks R1 and gets no answer”; numbered standard ACLs and wildcard masks are explained in “I can reach the router, but not the internet” and “The internet stopped working after the access list changed”.)

### What you should see

From `show access-lists 70`:

```text
Standard IP access list 70
    10 permit 10.70.200.0, wildcard bits 0.0.0.255
```

From `show snmp community`:

```text
Community name: LABRO
Community Index: LABRO
Community SecurityName: LABRO
storage-type: nonvolatile	 active	access-list: 70
```

The community string is `LABRO`, protected by `access-list: 70`, which only permits `10.70.200.0/24` (and implicitly denies everything else).

### Why this matters

When an ACL denies an SNMP poller, the router drops the request silently—just like a wrong community string.

## Check reachability to R1 from the collector side

Confirm `COLLECTOR` can reach `R1` at the IP layer.

On COLLECTOR:

```
ping -c 4 10.70.1.1
```

### What you should see

```text
PING 10.70.1.1 (10.70.1.1): 56 data bytes
64 bytes from 10.70.1.1: seq=0 ttl=255 time=2.766 ms
64 bytes from 10.70.1.1: seq=1 ttl=255 time=2.726 ms
64 bytes from 10.70.1.1: seq=2 ttl=255 time=2.964 ms
64 bytes from 10.70.1.1: seq=3 ttl=255 time=2.771 ms

--- 10.70.1.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.726/2.806/2.964 ms
```

All four pings succeed, confirming basic routing works.

### Why this matters

This rules out a link or routing outage, keeping focus on the ACL guarding SNMP.

## See the collector’s own address

Check `COLLECTOR`’s IP address and subnet mask to compare them with ACL `70`.

On COLLECTOR:

```
ip addr show eth0
```

### What you should see

```text
3346: eth0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc fq_codel state UNKNOWN qlen 1000
    link/ether 02:42:66:df:70:00 brd ff:ff:ff:ff:ff:ff
    inet 10.70.100.50/24 scope global eth0
       valid_lft forever preferred_lft forever
    inet6 fe80::42:66ff:fedf:7000/64 scope link 
       valid_lft forever preferred_lft forever
```

`COLLECTOR` sits in `10.70.100.0/24` (`10.70.100.50/24`), not `10.70.200.0/24`.

### Why this matters

You have found the cause: ACL `70` permits the wrong subnet, blocking every SNMP request from `COLLECTOR`.

## Permit the collector subnet

Remove the wrong `permit` line from ACL `70` and permit `10.70.100.0/24`.

On R1:

```
configure terminal
no access-list 70 permit 10.70.200.0 0.0.0.255
access-list 70 permit 10.70.100.0 0.0.0.255
end
```

### How it works

- `no access-list 70 permit 10.70.200.0 0.0.0.255` removes the wrong subnet entry from numbered standard ACL `70`.
- `access-list 70 permit 10.70.100.0 0.0.0.255` adds `COLLECTOR`’s subnet (`0.0.0.255` matches any host in `10.70.100.0/24`).

### What you should see

The prompt returns to `R1#`, and `%SYS-5-CONFIG_I` confirms the configuration change.

### Why this matters

Updating ACL `70` in place keeps the `LABRO` community string locked down to the approved management subnet instead of opening SNMP to everyone.

## Prove that it’s fixed

Display ACL `70` on `R1` to verify the updated entry.

On R1:

```
show access-lists 70
```

### What you should see

```text
Standard IP access list 70
    10 permit 10.70.100.0, wildcard bits 0.0.0.255
```

ACL `70` now permits only `10.70.100.0/24`, which covers `COLLECTOR` (`10.70.100.50`). This lab does not run an SNMP polling tool from `COLLECTOR`, so verifying ACL `70` confirms the block is removed.

### Why this matters

`COLLECTOR` now matches both the `LABRO` community string and ACL `70`, so `R1` should now accept SNMP polls from it.
