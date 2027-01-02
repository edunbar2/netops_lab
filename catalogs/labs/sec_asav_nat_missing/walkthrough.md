# “My PC can’t get to the server out on the internet”

## See the problem for yourself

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

## Check that the firewall is reachable

Ping `ASAV1`’s inside address (`10.10.10.1`) from `INSIDE_R` to confirm the link between the inside router and the firewall is up. (`ping` from a router is explained in “I can’t reach the shared folder on the other side”.)

On INSIDE_R:

```
ping 10.10.10.1
```

### What you should see

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.10.10.1, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 5/7/18 ms
```

All five replies arrive (`100 percent (5/5)`). Your round-trip times will differ.

### Why this matters

Traffic reaches `ASAV1`’s `inside` interface, so the failure is not a broken link between `INSIDE_R` and the firewall.

## Check the translation on the firewall

Simulate a ping from `INSIDE_PC` (`10.10.11.101`) to `INET_SRV` (`198.51.100.101`) with `packet-tracer`, list NAT rules with `show nat`, and inspect network objects with `show running-config object`.

Type these commands on `ASAV1`’s own screen in the lab. Click in the screen to type, and press Enter if it is blank. If the prompt ends in `>`, type `enable` and press Enter, then enter `admin` (the enable password in this lab) so the prompt ends in `#`. Enter one command at a time: long output stops at `<--- More --->`, and pressing Space shows the next page. The screen can’t scroll back, so read each page before you go on.

On ASAV1:

```
packet-tracer input inside icmp 10.10.11.101 8 0 198.51.100.101
show nat
show running-config object
```

### How it works

(How NAT and PAT work is explained in *Following a packet hop by hop* and *Sharing one public address*, and how an ASAv handles zones and routing in *How a firewall decides*.)

- `packet-tracer input inside icmp 10.10.11.101 8 0 198.51.100.101` traces a simulated packet arriving on `inside` without sending live traffic: `icmp` is the protocol, `10.10.11.101` is the source IP, `8 0` is ICMP type 8 code 0 (an echo request), and `198.51.100.101` is the destination IP. Read each numbered `Phase` and the final `Result:` block.
- In `Phase: 3`, `Type: NAT` with `Subtype: per-session` and blank `Config:` and `Additional Information:` lines means no NAT rule matched, so the packet leaves with its private source address unchanged.
- `show nat` lists the firewall’s NAT rules and hit counts. Empty output means no NAT rule is configured.
- `show running-config object` displays network objects (named hosts or subnets). Unlike IOS access lists and OSPF, Cisco ASA uses a normal subnet mask (`255.255.254.0` for `/23`) rather than a wildcard mask.

### What you should see

From `packet-tracer input inside icmp 10.10.11.101 8 0 198.51.100.101`:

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
found next-hop 203.0.113.1 using egress ifc  outside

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

`show nat` prints nothing.

From `show running-config object`:

```text
object network INSIDE_NET
 subnet 10.10.10.0 255.255.254.0
```

- `packet-tracer` ends with `Action: allow` and routes the packet out `outside` via `203.0.113.1` (your flow `id` will differ), so routing and policy allow it outbound. However, `Phase: 3` shows only `Subtype: per-session` with no rule under `Config:` and no translation under `Additional Information:`.
- `show nat` prints nothing—that empty output is the evidence that no NAT rule is configured on `ASAV1`.
- `object network INSIDE_NET` already covers `10.10.10.0/23` (including `10.10.11.101`), so the object exists, but it has no `nat` statement inside it.

### Why this matters

`ASAV1` forwards `INSIDE_PC`’s ping out `outside` with the private source IP `10.10.11.101`. `OUTSIDE_R` has no route back to `10.10.11.0/24`, so replies cannot return.

## Add the missing dynamic NAT rule

Add the dynamic NAT statement inside `object network INSIDE_NET`. If `ASAV1` asks about anonymous error reporting the first time you run `configure terminal`, type `N` and press Enter. Wait about 30 seconds after returning to `ASAV1#` before checking.

On ASAV1:

```
configure terminal
object network INSIDE_NET
nat (inside,outside) dynamic interface
end
<!-- wait 30 -->
```

### How it works

- `object network INSIDE_NET` opens the existing network object so you can add a rule to it. Placing `nat` inside an object is Object NAT (Auto NAT).
- In `nat (inside,outside) dynamic interface`, `inside` is the real (source) interface, `outside` is the mapped (destination) interface, and `dynamic interface` translates matching hosts to the `outside` interface’s IP address (`203.0.113.2`) using PAT so port numbers keep connections apart.

### What you should see

The prompt returns to `ASAV1#`. Wait about 30 seconds before testing from `INSIDE_PC`.

### Why this matters

Adding the rule inside `INSIDE_NET` tells `ASAV1` to translate `10.10.10.0/23` to its `outside` address whenever traffic crosses from `inside` to `outside`.

## Prove that it’s fixed

Repeat the ping from `INSIDE_PC` to `INET_SRV`, then check active translations on `ASAV1` with `show xlate` right away before the ICMP entry expires.

On INSIDE_PC:

```
ping -c 4 198.51.100.101
```

On ASAV1:

```
show xlate
```

### How it works

- `show xlate` lists the firewall’s active address translations. In the `Flags:` legend, `i` means dynamic and `r` means portmap (PAT).
- ICMP translation entries expire after 30 seconds of idle time (`timeout 0:00:30`), so run `show xlate` right after the ping.

### What you should see

From `ping -c 4 198.51.100.101` on `INSIDE_PC`:

```text
PING 198.51.100.101 (198.51.100.101): 56 data bytes
64 bytes from 198.51.100.101: seq=0 ttl=62 time=16.441 ms
64 bytes from 198.51.100.101: seq=1 ttl=62 time=10.415 ms
64 bytes from 198.51.100.101: seq=2 ttl=62 time=10.639 ms
64 bytes from 198.51.100.101: seq=3 ttl=62 time=10.401 ms

--- 198.51.100.101 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 10.401/11.974/16.441 ms
```

From `show xlate` on `ASAV1`:

```text
1 in use, 1 most used
Flags: D - DNS, e - extended, I - identity, i - dynamic, r - portmap,
       s - static, T - twice, N - net-to-net

ICMP PAT from inside:10.10.11.101/311 to outside:203.0.113.2/311 flags ri idle 0:00:03 timeout 0:00:30
```

All four replies arrive (`0% packet loss`; your times will differ). `show xlate` shows `INSIDE_PC` (`10.10.11.101`) dynamically port-mapped (`flags ri`) behind `ASAV1`’s `outside` address (`203.0.113.2`). Your ICMP identifier (`/311`) and `idle` timer will differ.

### Why this matters

The ping proves traffic now goes out and comes back, and `show xlate` proves `ASAV1` is translating `INSIDE_PC` to `203.0.113.2` rather than sending its private address out.
