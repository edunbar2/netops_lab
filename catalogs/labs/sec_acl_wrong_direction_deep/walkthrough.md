# “I can’t reach the server from my PC at all”

## See the problem for yourself

First check that `CORE1` can ping its neighbor `EDGE1` (`10.80.1.1`), then try to ping the server (`10.80.20.100`) from `USER_PC`. A ping with no answers takes about 13 seconds to finish, so wait until the prompt comes back.

On CORE1:

```
ping 10.80.1.1
```

On USER_PC:

```
ping -c 4 10.80.20.100
```

### What you should see

(`ping` and `-c` are explained in “I can print, but no websites open” and “I can’t reach the shared folder on the other side”.)

From `CORE1`:

```text
CORE1#ping 10.80.1.1
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.80.1.1, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/1/2 ms
```

From `USER_PC`:

```text
/ # ping -c 4 10.80.20.100
PING 10.80.20.100 (10.80.20.100): 56 data bytes

--- 10.80.20.100 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

`CORE1` reaches `10.80.1.1` (`5/5`), while `USER_PC` gets `100% packet loss` pinging `10.80.20.100`.

### Why this matters

`CORE1` itself is up and forwarding on its uplink, and you now have a failing user test to repeat after your fix.

## Find where the fault is

Look at the configuration on `Ethernet0/2` of `CORE1`, the gateway interface for the server VLAN.

On CORE1:

```
show running-config interface Ethernet0/2
```

### How it works

(`show running-config interface` is explained in “Since I moved desks, nothing works”, and `in` vs `out` direction in “How an access list decides”.)

If a console log line starting with `%SEC-6-IPACCESSLOGDP` appears by itself on `CORE1`, read the addresses and the numbers in parentheses:

- `10.80.20.100 -> 10.80.10.100` shows a packet traveling **from** the server (`10.80.20.100`) **back to** `USER_PC` (`10.80.10.100`).
- `(0/0)` means ICMP type `0`, code `0`, which is an **echo reply** (the answer to `ping`).

### What you should see

Before or during your command, a log line like this may appear by itself (your timestamp will differ):

```text
*Jan  1 00:36:30.301: %SEC-6-IPACCESSLOGDP: list USER_TO_SERVER denied icmp 10.80.20.100 -> 10.80.10.100 (0/0), 1 packet 
```

From `show running-config interface Ethernet0/2`:

```text
CORE1#show running-config interface Ethernet0/2
Building configuration...

Current configuration : 134 bytes
!
interface Ethernet0/2
 description server VLAN gateway
 ip address 10.80.20.1 255.255.255.0
 ip access-group USER_TO_SERVER in
end
```

`USER_TO_SERVER` is applied inbound (`in`) on `Ethernet0/2`, the server VLAN gateway.

### Why this matters

Because `in` filters packets *entering* `CORE1` through `Ethernet0/2`, `USER_TO_SERVER` is checking the server’s **replies** (`10.80.20.100 -> 10.80.10.100`) instead of traffic coming from the users. Those replies don’t match the user-to-server permit rules, so `CORE1` drops them.

## Make the fix

Move `USER_TO_SERVER` off `Ethernet0/2` and apply it inbound on `Ethernet0/1`, the interface where traffic from the user VLAN enters `CORE1`. Wait about 60 seconds after `end` before testing again.

On CORE1:

```
configure terminal
interface Ethernet0/2
no ip access-group USER_TO_SERVER in
exit
interface Ethernet0/1
ip access-group USER_TO_SERVER in
end
<!-- wait 60 -->
```

### How it works

(`ip access-group` and `no ip access-group` are explained in “We blocked that traffic, but it still gets through”.)

The rules inside `USER_TO_SERVER` do not change; you only move the inbound attachment from the server-facing port (`Ethernet0/2`) to the user-facing port (`Ethernet0/1`).

### What you should see

```text
CORE1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
CORE1(config)#interface Ethernet0/2
CORE1(config-if)#no ip access-group USER_TO_SERVER in
CORE1(config-if)#exit
CORE1(config)#interface Ethernet0/1
CORE1(config-if)#ip access-group USER_TO_SERVER in
CORE1(config-if)#end
```

A `%SYS-5-CONFIG_I` message may appear afterward, noting that the configuration changed.

### Why this matters

Placing `USER_TO_SERVER in` on `Ethernet0/1` filters packets entering from the user network while letting server replies return freely through `Ethernet0/2`.

## Prove that it's fixed

Repeat both pings.

On CORE1:

```
ping 10.80.1.1
```

On USER_PC:

```
ping -c 4 10.80.20.100
```

### What you should see

From `CORE1`:

```text
CORE1#ping 10.80.1.1
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.80.1.1, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/1/2 ms
```

From `USER_PC`:

```text
/ # ping -c 4 10.80.20.100
PING 10.80.20.100 (10.80.20.100): 56 data bytes
64 bytes from 10.80.20.100: seq=0 ttl=63 time=2.998 ms
64 bytes from 10.80.20.100: seq=1 ttl=63 time=2.463 ms
64 bytes from 10.80.20.100: seq=2 ttl=63 time=2.614 ms
64 bytes from 10.80.20.100: seq=3 ttl=63 time=2.765 ms

--- 10.80.20.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 2.463/2.710/2.998 ms
```

`CORE1` still pings `10.80.1.1` (`5/5`), and `USER_PC` now receives all four replies from `10.80.20.100` (`0% packet loss`).

### Why this matters

Moving `USER_TO_SERVER` to `Ethernet0/1` fixed the return-traffic drop while keeping the policy active on the user-facing interface.
