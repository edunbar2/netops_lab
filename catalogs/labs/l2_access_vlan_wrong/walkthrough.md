# “My PC can’t reach its gateway at all”

## See the problem for yourself

Before you change anything, make the failure happen on `PC1`, and check that `PC2` can still reach its own gateway (`10.10.20.1`). A ping with no replies takes about 13 seconds, so wait until the prompt returns.

On PC1:

```
ping -c 4 10.10.10.1
```

On PC2:

```
ping -c 4 10.10.20.1
```

### How it works

(`ping`, `-c`, and reading replies and loss are explained in “I can print, but no websites open”.)

- On a healthy link, the first ping reply (or two) can still be missing while the devices learn each other’s hardware (MAC) addresses before forwarding traffic. The later replies confirm the path actually works.

### What you should see

From `PC1`:

```text
PING 10.10.10.1 (10.10.10.1): 56 data bytes

--- 10.10.10.1 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

From `PC2`:

```text
PING 10.10.20.1 (10.10.20.1): 56 data bytes
64 bytes from 10.10.20.1: seq=1 ttl=255 time=2.661 ms
64 bytes from 10.10.20.1: seq=2 ttl=255 time=2.691 ms
64 bytes from 10.10.20.1: seq=3 ttl=255 time=2.842 ms

--- 10.10.20.1 ping statistics ---
4 packets transmitted, 3 packets received, 25% packet loss
round-trip min/avg/max = 2.661/2.731/2.842 ms
```

`PC1` gets no replies (`100% packet loss`). `PC2` misses `seq=0` (`25% packet loss`) while hardware addresses are learned, then receives `seq=1`, `seq=2`, and `seq=3` with `ttl=255`.

### Why this matters

You now have a failing test on `PC1` to repeat after your fix, and `PC2` shows that its own gateway (`10.10.20.1`) still answers.

## Check the PC’s own settings

Look at `PC1`’s IP address and routing table to make sure the fault is not on the PC itself.

On PC1:

```
ip addr show eth0
ip route
```

### What you should see

(`ip addr show` and `ip route` are explained in “I can print, but no websites open”.)

Keeping only the address line from `ip addr show eth0`, followed by `ip route`:

```text
    inet 10.10.10.101/24 scope global eth0
default via 10.10.10.1 dev eth0
10.10.10.0/24 dev eth0 scope link  src 10.10.10.101
```

`PC1` has the right address (`10.10.10.101/24`) and points its default route at `10.10.10.1`.

### Why this matters

Starting at the desk ruled out `PC1`’s own settings, so check the switch port it plugs into next: `ACC1`.

## Find the PC’s port on the switch

List the ports on `ACC1` to see which one connects to `PC1` and which VLAN it is in.

On ACC1:

```
show interfaces status
```

### What you should see

(`show interfaces status` is explained in “My desk connection is stuck at an old speed” and “My PC is plugged in, but nothing loads”; trunks in “I can’t reach the management tools”; and port-channels like `Po12` in “We added a second link, and now nothing gets across”.)

Leaving out the unused ports (`Et0/3` through `Et7/3`, all `connected` in VLAN `1`):

```text
Port         Name               Status       Vlan       Duplex  Speed Type
Et0/0        to DIST1           connected    trunk        full   auto 10/100/1000BaseTX
Et0/1        to ACC2            connected    trunk        full   auto 10/100/1000BaseTX
Et0/2        to PC1             connected    20           full   auto 10/100/1000BaseTX
Po12                            connected    trunk        full   auto 10/100/1000BaseTX
```

`PC1` is on `Et0/2`, its status is `connected`, and its `Vlan` column shows `20`.

### Why this matters

You now know the exact port name (`Et0/2`) and see a VLAN worth checking closely.

## Check which VLAN the port is in

Check `ACC1`’s VLAN list and inspect the switching settings on `Ethernet0/2`.

On ACC1:

```
show vlan brief
show interfaces Ethernet0/2 switchport
```

### What you should see

(`show vlan brief` is explained in “Since I moved desks, nothing works”, and `show interfaces ... switchport` in “Please get my desk ready for a phone”.)

From `show vlan brief`, leaving out row `1` (`default`, which holds the unused ports) and the `1002`–`1005` rows:

```text
VLAN Name                             Status    Ports
---- -------------------------------- --------- -------------------------------
10   USERS_A                          active
20   USERS_B                          active    Et0/2
100  NATIVE                           active
```

From `show interfaces Ethernet0/2 switchport`, keeping only the lines that matter:

```text
Name: Et0/2
Switchport: Enabled
Administrative Mode: static access
Operational Mode: static access
Access Mode VLAN: 20 (USERS_B)
```

`Et0/2` is an access port in VLAN `20` (`USERS_B`), and VLAN `10` (`USERS_A`) has no ports at all.

### Why this matters

`PC1`’s address (`10.10.10.101/24`) and gateway (`10.10.10.1`) belong to VLAN `10` (`USERS_A`). Putting `Et0/2` in VLAN `20` cuts `PC1` off from its gateway. You have found the cause.

## Move the port to the right VLAN

Move `Ethernet0/2` on `ACC1` into VLAN `10`. After `end`, wait about 30 seconds for the change to settle before testing.

On ACC1:

```
configure terminal
interface Ethernet0/2
switchport access vlan 10
end
<!-- wait 30 -->
```

### How it works

(Configuration levels, `interface`, and `end` are explained in “I can’t reach the shared folder on the other side”, and `switchport access vlan` in “Since I moved desks, nothing works”.)

This replaces `switchport access vlan 20` on `Ethernet0/2` with VLAN `10`.

### What you should see

```text
ACC1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
ACC1(config)#interface Ethernet0/2
ACC1(config-if)#switchport access vlan 10
ACC1(config-if)#end
```

### Why this matters

You changed one setting on one port. It fixes the fault directly and is easy to undo if needed.

## Prove that it’s fixed

Repeat the gateway ping from `PC1`, then ping `PC2` (`10.10.20.102`) in VLAN `20` to confirm traffic crosses between VLANs.

On PC1:

```
ping -c 4 10.10.10.1
ping -c 4 10.10.20.102
```

### What you should see

From `ping -c 4 10.10.10.1`:

```text
PING 10.10.10.1 (10.10.10.1): 56 data bytes
64 bytes from 10.10.10.1: seq=0 ttl=255 time=5.104 ms
64 bytes from 10.10.10.1: seq=1 ttl=255 time=2.708 ms
64 bytes from 10.10.10.1: seq=2 ttl=255 time=2.783 ms
64 bytes from 10.10.10.1: seq=3 ttl=255 time=2.522 ms

--- 10.10.10.1 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.522/3.279/5.104 ms
```

From `ping -c 4 10.10.20.102`:

```text
PING 10.10.20.102 (10.10.20.102): 56 data bytes
64 bytes from 10.10.20.102: seq=2 ttl=63 time=6.106 ms
64 bytes from 10.10.20.102: seq=3 ttl=63 time=6.423 ms

--- 10.10.20.102 ping statistics ---
4 packets transmitted, 2 packets received, 50% packet loss
round-trip min/avg/max = 6.106/6.264/6.423 ms
```

`PC1` now reaches its gateway `10.10.10.1` with `0% packet loss` (`ttl=255`). On the ping to `PC2`, `seq=0` and `seq=1` are lost (`50% packet loss`) while the devices learn each other’s hardware addresses, then `seq=2` and `seq=3` return with `ttl=63` (one router hop between VLAN `10` and VLAN `20`).

### Why this matters

`PC1` can reach both its own gateway and `PC2` in the other VLAN, and the port’s VLAN was the only setting you changed.
