# “Everything local works, but we can’t get out”

## See the firewall fail to forward

Ping `INET_SRV` (`198.51.100.101`) from `INSIDE_PC` to confirm the failure reported in the ticket. (`ping` and `-c` are explained in “I can print, but no websites open”.)

On INSIDE_PC:

```
ping -c 4 198.51.100.101
```

### What you should see

```text
PING 198.51.100.101 (198.51.100.101): 56 data bytes

--- 198.51.100.101 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

The four pings time out with `100% packet loss` (about 13 seconds).

### Why this matters

This confirms the reported symptom before you change anything, and gives you a test to repeat after the fix.

## Check the routes on the firewall

Check `ASAV1`’s routing table, its interface addresses, and a simulated packet trace from `inside` to `INET_SRV`.

Type these commands on `ASAV1`’s own screen in the lab. Click in the screen to type, and press Enter if it is blank. If the prompt ends in `>`, type `enable` and press Enter, then enter `admin` (the enable password in this lab) so the prompt ends in `#`. Enter one command at a time: long output stops at `<--- More --->`, and pressing Space shows the next page. The screen can’t scroll back, so read each page before you go on.

On ASAV1:

```
show route
show interface ip brief
packet-tracer input inside icmp 10.10.10.10 8 0 198.51.100.101
```

### How it works

(How a Cisco ASAv handles zones, security levels, and a default route is explained in *How a firewall decides*.)

- `show route` is the ASA version of `show ip route`. It uses the same `C`, `L`, `S`, and `S*` codes, but shows normal subnet masks (`255.255.255.252` for `/30`) and interface names (`outside`, `inside`, `dmz`).
- `show interface ip brief` is the ASA version of `show ip interface brief` (`ip` goes after `interface`).
- `packet-tracer input inside icmp 10.10.10.10 8 0 198.51.100.101` traces a simulated packet arriving on `inside` without sending live traffic: `icmp` is the protocol, `10.10.10.10` is the source IP, `8 0` is ICMP type 8 code 0 (an echo request), and `198.51.100.101` is the destination IP. Read each numbered `Phase` and the final `Result:` block. Because it does not send real traffic or ARP requests, it cannot catch a next hop that does not actually exist on the link.

### What you should see

From `show route`:

```text
Codes: L - local, C - connected, S - static, R - RIP, M - mobile, B - BGP
       D - EIGRP, EX - EIGRP external, O - OSPF, IA - OSPF inter area 
       N1 - OSPF NSSA external type 1, N2 - OSPF NSSA external type 2
       E1 - OSPF external type 1, E2 - OSPF external type 2, V - VPN
       i - IS-IS, su - IS-IS summary, L1 - IS-IS level-1, L2 - IS-IS level-2
       ia - IS-IS inter area, * - candidate default, U - per-user static route
       o - ODR, P - periodic downloaded static route, + - replicated route
Gateway of last resort is 203.0.113.254 to network 0.0.0.0

S*       0.0.0.0 0.0.0.0 [1/0] via 203.0.113.254, outside
C        10.10.10.0 255.255.255.0 is directly connected, inside
L        10.10.10.1 255.255.255.255 is directly connected, inside
S        10.10.11.0 255.255.255.0 [1/0] via 10.10.10.254, inside
C        10.10.20.0 255.255.255.0 is directly connected, dmz
L        10.10.20.1 255.255.255.255 is directly connected, dmz
S        10.10.21.0 255.255.255.0 [1/0] via 10.10.20.254, dmz
C        203.0.113.0 255.255.255.252 is directly connected, outside
L        203.0.113.2 255.255.255.255 is directly connected, outside
```

From `show interface ip brief`:

```text
Interface                  IP-Address      OK? Method Status                Protocol
GigabitEthernet0/0         unassigned      YES unset  administratively down down
GigabitEthernet0/1         203.0.113.2     YES CONFIG up                    up  
GigabitEthernet0/2         10.10.10.1      YES CONFIG up                    up  
GigabitEthernet0/3         10.10.20.1      YES CONFIG up                    up  
GigabitEthernet0/4         unassigned      YES unset  administratively down down
GigabitEthernet0/5         unassigned      YES unset  administratively down down
GigabitEthernet0/6         unassigned      YES unset  administratively down down
Management0/0              unassigned      YES unset  administratively down down
```

From `packet-tracer input inside icmp 10.10.10.10 8 0 198.51.100.101`:

```text
Phase: 1
Type: ACCESS-LIST
Subtype: 
Result: ALLOW
Config:
Implicit Rule
Additional Information:
MAC Access list

Phase: 2
Type: ROUTE-LOOKUP
Subtype: Resolve Egress Interface
Result: ALLOW
Config:
Additional Information:
found next-hop 203.0.113.254 using egress ifc  outside

Phase: 3
Type: NAT
Subtype: 
Result: ALLOW
Config:
object network INSIDE_NET
 nat (inside,outside) dynamic interface
Additional Information:
Dynamic translate 10.10.10.10/0 to 203.0.113.2/24067

Phase: 4
Type: NAT
Subtype: per-session
Result: ALLOW
Config:
Additional Information:

Phase: 5
Type: IP-OPTIONS
Subtype: 
Result: ALLOW
Config:
Additional Information:

Phase: 6
Type: QOS
Subtype: 
Result: ALLOW
Config:
Additional Information:

Phase: 7
Type: INSPECT
Subtype: np-inspect
Result: ALLOW
Config:
Additional Information:

Phase: 8
Type: FLOW-CREATION
Subtype: 
Result: ALLOW
Config:
Additional Information:
New flow created with id 5, packet dispatched to next module

Result:
input-interface: inside
input-status: up
input-line-status: up
output-interface: outside
output-status: up
output-line-status: up
Action: allow
```

- `show route` shows `S* 0.0.0.0 0.0.0.0 [1/0] via 203.0.113.254, outside` and `Gateway of last resort is 203.0.113.254 to network 0.0.0.0`.
- `outside` (`GigabitEthernet0/1`) is `203.0.113.2` on the connected `/30` subnet `203.0.113.0 255.255.255.252`. A `/30` has only two usable host addresses: `203.0.113.1` and `203.0.113.2`. Since `ASAV1` uses `.2`, the neighbor (`OUTSIDE_R`) is `203.0.113.1`—`203.0.113.254` is not even in that subnet.
- Notice `packet-tracer` still prints `Action: allow` (your translated port and flow `id` will differ). The real clue is `found next-hop 203.0.113.254 using egress ifc  outside` in `Phase: 2`, matching the wrong default route in `show route`.

### Why this matters

`ASAV1` sends all unknown outside traffic toward `203.0.113.254`, which is not a valid neighbor on the `outside` `/30` link, so packets never reach `OUTSIDE_R`.

## Set the next hop to the outside router

Replace the wrong default route with one pointing to `203.0.113.1`. If `ASAV1` asks about anonymous error reporting the first time you run `configure terminal`, type `N` and press Enter. Wait about 30 seconds after returning to `ASAV1#` before checking.

On ASAV1:

```
configure terminal
no route outside 0.0.0.0 0.0.0.0 203.0.113.254
route outside 0.0.0.0 0.0.0.0 203.0.113.1
end
<!-- wait 30 -->
```

### How it works

On Cisco ASA, a static route uses `route <nameif> <network> <mask> <next-hop>`: there is no `ip` keyword at the front, and the egress interface name (`outside`) comes before the destination. Putting `no` in front removes the old default route before adding the right one.

### What you should see

The prompt returns to `ASAV1#`. Wait about 30 seconds before testing.

### Why this matters

Pointing `0.0.0.0 0.0.0.0` at `203.0.113.1` sends outside-bound traffic to `OUTSIDE_R`, the actual peer on the `outside` `/30` link.

## Prove that it’s fixed

Check `show route` and `packet-tracer` on `ASAV1`, then repeat the ping from `INSIDE_PC` to `INET_SRV`.

On ASAV1:

```
show route
packet-tracer input inside icmp 10.10.10.10 8 0 198.51.100.101
```

On INSIDE_PC:

```
ping -c 4 198.51.100.101
```

### What you should see

From `show route`:

```text
Codes: L - local, C - connected, S - static, R - RIP, M - mobile, B - BGP
       D - EIGRP, EX - EIGRP external, O - OSPF, IA - OSPF inter area 
       N1 - OSPF NSSA external type 1, N2 - OSPF NSSA external type 2
       E1 - OSPF external type 1, E2 - OSPF external type 2, V - VPN
       i - IS-IS, su - IS-IS summary, L1 - IS-IS level-1, L2 - IS-IS level-2
       ia - IS-IS inter area, * - candidate default, U - per-user static route
       o - ODR, P - periodic downloaded static route, + - replicated route
Gateway of last resort is 203.0.113.1 to network 0.0.0.0

S*       0.0.0.0 0.0.0.0 [1/0] via 203.0.113.1, outside
C        10.10.10.0 255.255.255.0 is directly connected, inside
L        10.10.10.1 255.255.255.255 is directly connected, inside
S        10.10.11.0 255.255.255.0 [1/0] via 10.10.10.254, inside
C        10.10.20.0 255.255.255.0 is directly connected, dmz
L        10.10.20.1 255.255.255.255 is directly connected, dmz
S        10.10.21.0 255.255.255.0 [1/0] via 10.10.20.254, dmz
C        203.0.113.0 255.255.255.252 is directly connected, outside
L        203.0.113.2 255.255.255.255 is directly connected, outside
```

From `packet-tracer input inside icmp 10.10.10.10 8 0 198.51.100.101`:

```text
Phase: 1
Type: ROUTE-LOOKUP
Subtype: Resolve Egress Interface
Result: ALLOW
Config:
Additional Information:
found next-hop 203.0.113.1 using egress ifc  outside

Phase: 2
Type: NAT
Subtype: 
Result: ALLOW
Config:
object network INSIDE_NET
 nat (inside,outside) dynamic interface
Additional Information:
Dynamic translate 10.10.10.10/0 to 203.0.113.2/54036

Phase: 3
Type: NAT
Subtype: per-session
Result: ALLOW
Config:
Additional Information:

Phase: 4
Type: IP-OPTIONS
Subtype: 
Result: ALLOW
Config:
Additional Information:

Phase: 5
Type: QOS
Subtype: 
Result: ALLOW
Config:
Additional Information:

Phase: 6
Type: INSPECT
Subtype: np-inspect
Result: ALLOW
Config:
Additional Information:

Phase: 7
Type: FLOW-CREATION
Subtype: 
Result: ALLOW
Config:
Additional Information:
New flow created with id 6, packet dispatched to next module

Result:
input-interface: inside
input-status: up
input-line-status: up
output-interface: outside
output-status: up
output-line-status: up
Action: allow
```

From `ping -c 4 198.51.100.101` on `INSIDE_PC`:

```text
PING 198.51.100.101 (198.51.100.101): 56 data bytes
64 bytes from 198.51.100.101: seq=0 ttl=62 time=12.774 ms
64 bytes from 198.51.100.101: seq=1 ttl=62 time=12.181 ms
64 bytes from 198.51.100.101: seq=2 ttl=62 time=10.354 ms
64 bytes from 198.51.100.101: seq=3 ttl=62 time=12.146 ms

--- 198.51.100.101 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 10.354/11.863/12.774 ms
```

- `show route` now shows `Gateway of last resort is 203.0.113.1 to network 0.0.0.0` and `S* 0.0.0.0 0.0.0.0 [1/0] via 203.0.113.1, outside`.
- `packet-tracer` says `Action: allow` just like before, so look at `Phase: 1`: the next hop is now `203.0.113.1` (your translated port and flow `id` will differ).
- All four pings from `INSIDE_PC` get replies (`0% packet loss`; your round-trip times will differ).

### Why this matters

`show route` confirms the corrected next hop, and the successful ping proves traffic now forwards through `ASAV1` to `INET_SRV` and returns.
