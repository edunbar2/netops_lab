# “R1_ABR and R2_AREA0 can’t become neighbors”

## See the problem for yourself

Ping `10.20.20.101` (`SERVER_PC`) from `AREA10_PC`, then check `R1_ABR`’s OSPF neighbors. A ping with no replies takes about 13 seconds, so wait until the prompt returns.

On AREA10_PC:

```
ping -c 4 10.20.20.101
```

On R1_ABR:

```
show ip ospf neighbor
```

### What you should see

(`ping` and `-c` are explained in “I can print, but no websites open”, and `show ip ospf neighbor` in “The new branch can’t reach head office”.)

From `AREA10_PC`:

```text
PING 10.20.20.101 (10.20.20.101): 56 data bytes

--- 10.20.20.101 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

From `R1_ABR`:

```text
Neighbor ID     Pri   State           Dead Time   Address         Interface
3.3.3.3           1   FULL/DR         00:00:39    10.0.13.2       Ethernet0/1
```

`AREA10_PC` loses all four pings (`100% packet loss`), and `R1_ABR` sees only `3.3.3.3` (`R3_AREA10`) on `Ethernet0/1`—`R2_AREA0` (`2.2.2.2`) is missing.

### Why this matters

You now have a failing reachability test and a missing OSPF neighbor on `R1_ABR`.

## Find where the neighbors stop

Ping `R2_AREA0` (`10.0.12.2`) directly from `R1_ABR`, then inspect the OSPF interface status and running configuration of `Ethernet0/0` on both routers.

On R1_ABR:

```
ping 10.0.12.2
show ip ospf interface Ethernet0/0
show running-config interface Ethernet0/0
```

On R2_AREA0:

```
show ip ospf interface Ethernet0/0
show running-config interface Ethernet0/0
```

### How it works

(`show ip ospf interface` is explained in “We added a router, but nobody can use it”, `show running-config interface` in “Since I moved desks, nothing works”, and why OSPF neighbors need matching authentication in the lesson *How routers become OSPF neighbors*.)

- `Cryptographic authentication enabled` and `Youngest key id is 1` at the end of `show ip ospf interface` confirm the port signs its OSPF packets with an MD5 key.
- `ip ospf authentication message-digest` turns on MD5 authentication on the interface, and `ip ospf message-digest-key 1 md5 <key>` sets key ID `1` and the shared secret string. The authentication type, key ID, and key string must all match on both ends.

### What you should see

From `R1_ABR`’s ping (one packet can drop while the routers learn each other’s hardware addresses):

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.0.12.2, timeout is 2 seconds:
.!!!!
Success rate is 80 percent (4/5), round-trip min/avg/max = 1/1/2 ms
```

From `R1_ABR`’s `show ip ospf interface Ethernet0/0`, keeping the key lines:

```text
Ethernet0/0 is up, line protocol is up
  Internet Address 10.0.12.1/30, Interface ID 2, Area 0
  Process ID 10, Router ID 1.1.1.1, Network Type BROADCAST, Cost: 10
  Timer intervals configured, Hello 10, Dead 40, Wait 40, Retransmit 5
  Neighbor Count is 0, Adjacent neighbor count is 0
  Cryptographic authentication enabled
    Youngest key id is 1
```

From `R1_ABR`’s `show running-config interface Ethernet0/0`:

```text
interface Ethernet0/0
 description to R2_AREA0
 ip address 10.0.12.1 255.255.255.252
 ip ospf authentication message-digest
 ip ospf message-digest-key 1 md5 cisco
 ip ospf 10 area 0
end
```

From `R2_AREA0`’s `show ip ospf interface Ethernet0/0`, keeping the key lines:

```text
Ethernet0/0 is up, line protocol is up
  Internet Address 10.0.12.2/30, Interface ID 2, Area 0
  Process ID 10, Router ID 2.2.2.2, Network Type BROADCAST, Cost: 10
  Timer intervals configured, Hello 10, Dead 40, Wait 40, Retransmit 5
  Neighbor Count is 0, Adjacent neighbor count is 0
  Cryptographic authentication enabled
    Youngest key id is 1
```

From `R2_AREA0`’s `show running-config interface Ethernet0/0`:

```text
interface Ethernet0/0
 description to R1_ABR
 ip address 10.0.12.2 255.255.255.252
 ip ospf authentication message-digest
 ip ospf message-digest-key 1 md5 wrongkey
 ip ospf 10 area 0
end
```

Both ends have `up`/`up`, matching area (`0`), matching `Network Type` (`BROADCAST`), matching timers (`Hello 10, Dead 40`), and key ID `1`—but `R1_ABR` uses key `cisco` while `R2_AREA0` uses `wrongkey`.

### Why this matters

Because the routers can ping each other and everything except the MD5 key matches, the wrong authentication key is why both sides reject each other’s Hellos.

## Look at the key on the other end

Filter the running configuration on both routers to view only their `message-digest` lines side by side.

On R2_AREA0:

```
show running-config | include message-digest
```

On R1_ABR:

```
show running-config | include message-digest
```

### What you should see

(`| include` is explained in “Which router is this switch connected to?”.)

From `R2_AREA0`:

```text
 ip ospf authentication message-digest
 ip ospf message-digest-key 1 md5 wrongkey
```

From `R1_ABR`:

```text
 ip ospf authentication message-digest
 ip ospf message-digest-key 1 md5 cisco
```

`R2_AREA0` has `wrongkey` while `R1_ABR` has `cisco`.

### Why this matters

Filtering for `message-digest` confirms no other interface holds a conflicting MD5 key and gives you a quick check of the exact lines to remove.

## Remove the authentication on both ends

Both ends must match for OSPF authentication. Turn off MD5 authentication and remove key `1` on `Ethernet0/0` on both `R1_ABR` and `R2_AREA0`, then wait about 60 seconds for the neighbor relationship and routes to settle.

On R1_ABR:

```
configure terminal
interface Ethernet0/0
no ip ospf authentication message-digest
no ip ospf message-digest-key 1
end
```

On R2_AREA0:

```
configure terminal
interface Ethernet0/0
no ip ospf authentication message-digest
no ip ospf message-digest-key 1
end
<!-- wait 60 -->
```

### How it works

(`no` in front of a command is explained in “I can’t reach the shared folder on the other side”.)

- `no ip ospf authentication message-digest` disables MD5 authentication on the interface, and `no ip ospf message-digest-key 1` deletes the key so no leftover secret stays behind.
- You could also make both ends use the same MD5 key; here, removing authentication on both ends brings both ports back to matching unauthenticated OSPF.

### What you should see

Both prompts return to `#`. Wait about 60 seconds before checking.

### Why this matters

With matching authentication settings (none on either side), `R1_ABR` and `R2_AREA0` stop dropping each other’s OSPF Hellos.

## Prove that it’s fixed

Check `show ip ospf neighbor` on both routers, then repeat the ping from `AREA10_PC` to `SERVER_PC` (`10.20.20.101`).

On R1_ABR:

```
show ip ospf neighbor
```

On R2_AREA0:

```
show ip ospf neighbor
```

On AREA10_PC:

```
ping -c 4 10.20.20.101
```

### What you should see

During the wait, each router logs the new adjacency (your timestamps will differ). On `R1_ABR`:

```text
*Dec 31 16:56:42.101: %OSPF-5-ADJCHG: Process 10, Nbr 2.2.2.2 on Ethernet0/0 from LOADING to FULL, Loading Done
```

```text
Neighbor ID     Pri   State           Dead Time   Address         Interface
2.2.2.2           1   FULL/DR         00:00:30    10.0.12.2       Ethernet0/0
3.3.3.3           1   FULL/DR         00:00:32    10.0.13.2       Ethernet0/1
```

From `R2_AREA0`:

```text
*Dec 31 16:56:42.102: %OSPF-5-ADJCHG: Process 10, Nbr 1.1.1.1 on Ethernet0/0 from LOADING to FULL, Loading Done
```

```text
Neighbor ID     Pri   State           Dead Time   Address         Interface
4.4.4.4           1   FULL/DR         00:00:38    10.0.24.2       Ethernet0/1
1.1.1.1           1   FULL/BDR        00:00:39    10.0.12.1       Ethernet0/0
```

From `AREA10_PC`:

```text
PING 10.20.20.101 (10.20.20.101): 56 data bytes
64 bytes from 10.20.20.101: seq=0 ttl=60 time=3.542 ms
64 bytes from 10.20.20.101: seq=1 ttl=60 time=3.981 ms
64 bytes from 10.20.20.101: seq=2 ttl=60 time=4.153 ms
64 bytes from 10.20.20.101: seq=3 ttl=60 time=3.992 ms

--- 10.20.20.101 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 3.542/3.917/4.153 ms
```

`R1_ABR` and `R2_AREA0` are now `FULL` neighbors on `Ethernet0/0`, and all four pings succeed (`0% packet loss`, `ttl=60`).

### Why this matters

Restoring matching authentication settings brought up the `R1_ABR`–`R2_AREA0` adjacency and reconnected area `10` to `SERVER_PC`.
