# “Our web page only opens from the inside”

## See the HTTPS problem from outside

Test TCP port `443` on the published public address `203.0.113.100` from `OUTSIDE_CLIENT`. The connection waits 5 seconds before giving up.

On OUTSIDE_CLIENT:

```
nc -vv -w 5 203.0.113.100 443
```

### How it works

(`nc` is explained in “We blocked that traffic, but it still gets through”.)

Without `-z`, `nc` still tries to open TCP port `443`. `-vv` prints extra detail (`sent 0, rcvd 0`), and `-w 5` waits up to `5` seconds before giving up.

### What you should see

```text
/ # nc -vv -w 5 203.0.113.100 443
nc: 203.0.113.100 (203.0.113.100:443): Operation timed out
sent 0, rcvd 0
```

`Operation timed out` means no reply came back at all, which points to packets being silently dropped on the path.

### Why this matters

You now have a failing outside test to repeat after you update the firewall.

## Check the outside ACL and the static NAT

Check the access lists, interface bindings, NAT rules, and a simulated HTTPS packet on `ASAV1`. These commands need privileged EXEC mode (a prompt ending in `#`).

On ASAV1:

```
show access-list
show running-config access-group
show nat
packet-tracer input outside tcp 198.51.100.100 12345 203.0.113.100 443
```

### How it works

(`packet-tracer` is introduced in “SENK Guided Build: ASAv Inside-Outside Dynamic NAT Baseline”, and static NAT with real vs mapped addresses is explained in “What a firewall does to addresses”.)

- `show access-list` prints every ASA access list, its element count, `hitcnt` (match counter), and a rule hash at the end of each line. `any4` matches any IPv4 address.
- `show running-config access-group` shows which access list is bound to each interface and direction.
- `show nat` lists NAT rules by section and shows `translate_hits` (outbound, real-to-mapped) and `untranslate_hits` (inbound, mapped-to-real).
- `packet-tracer input outside tcp 198.51.100.100 12345 203.0.113.100 443` simulates an HTTPS packet from `198.51.100.100` port `12345` to `203.0.113.100` port `443` arriving on `outside`.

### What you should see

```text
ASAV1#show access-list
access-list cached ACL log flows: total 0, denied 0 (deny-flow-max 4096)
            alert-interval 300
access-list OUTSIDE_IN; 1 elements; name hash: 0xe01d8199
access-list OUTSIDE_IN line 1 extended permit icmp any4 any4 (hitcnt=0) 0xc475488f 
ASAV1#show running-config access-group
access-group OUTSIDE_IN in interface outside
ASAV1#show nat

Auto NAT Policies (Section 2)
1 (dmz) to (outside) source static DMZ_WEB 203.0.113.100 
    translate_hits = 0, untranslate_hits = 3
2 (inside) to (outside) source dynamic INSIDE_NET interface 
    translate_hits = 0, untranslate_hits = 0
ASAV1#packet-tracer input outside tcp 198.51.100.100 12345 203.0.113.100 443

Phase: 1
Type: ACCESS-LIST
Subtype: 
Result: ALLOW
Config:
Implicit Rule
Additional Information:
MAC Access list

Phase: 2
Type: UN-NAT
Subtype: static
Result: ALLOW
Config:
object network DMZ_WEB
 nat (dmz,outside) static 203.0.113.100
Additional Information:
NAT divert to egress interface dmz
Untranslate 203.0.113.100/443 to 10.80.30.100/443

Phase: 3
Type: ACCESS-LIST
Subtype: 
Result: DROP
Config:
Implicit Rule
Additional Information:

Result:
input-interface: outside
input-status: up
input-line-status: up
output-interface: dmz
output-status: up
output-line-status: up
Action: drop
Drop-reason: (acl-drop) Flow is denied by configured rule
```

- `OUTSIDE_IN` is applied inbound on `outside`, and its only rule permits `icmp any4 any4`.
- Static NAT rule `1` translates `203.0.113.100` to `DMZ_WEB` (`10.80.30.100`), and `untranslate_hits = 3` shows it is already matching inbound packets.
- In `packet-tracer`, Phase `2` (`UN-NAT`) is `ALLOW` and translates `203.0.113.100/443` to `10.80.30.100/443`. Phase `3` (`ACCESS-LIST`) hits `Implicit Rule` and drops the packet with `Drop-reason: (acl-drop) Flow is denied by configured rule`.

### Why this matters

Address translation already works. The firewall drops HTTPS only because `OUTSIDE_IN` has no permit rule for TCP port `443` to the real server address `10.80.30.100`.

## Add the HTTPS permit for the published server

Add an extended permit rule for TCP port `443` to `OUTSIDE_IN`, using the server’s **real** IP address (`10.80.30.100`). Wait about 30 seconds after `end` before testing again.

On ASAV1:

```
configure terminal
access-list OUTSIDE_IN extended permit tcp any host 10.80.30.100 eq 443
end
<!-- wait 30 -->
```

### How it works

On Cisco ASA 8.3 and newer, inbound access lists check the **real** IP address (`10.80.30.100`), not the mapped public address (`203.0.113.100`), as explained in “What a firewall does to addresses”. When displayed back, the ASA writes `eq https` for port `443`.

### What you should see

The prompt enters `ASAV1(config)#`, accepts the access-list line, and returns to `ASAV1#`. On a narrow console, the ASA may redraw and shorten the echoed line with `$` as it prints; that is normal terminal wrapping.

### Why this matters

Permitting only TCP port `443` to `host 10.80.30.100` publishes the HTTPS service without opening other ports or hosts in the DMZ.

## Prove that it's fixed

Check `OUTSIDE_IN` and rerun `packet-tracer` on `ASAV1`.

On ASAV1:

```
show access-list
packet-tracer input outside tcp 198.51.100.100 12345 203.0.113.100 443
```

### What you should see

```text
ASAV1#show access-list
access-list cached ACL log flows: total 0, denied 0 (deny-flow-max 4096)
            alert-interval 300
access-list OUTSIDE_IN; 2 elements; name hash: 0xe01d8199
access-list OUTSIDE_IN line 1 extended permit icmp any4 any4 (hitcnt=0) 0xc475488f 
access-list OUTSIDE_IN line 2 extended permit tcp any host 10.80.30.100 eq https (hitcnt=0) 0xbca12b5a 
ASAV1#packet-tracer input outside tcp 198.51.100.100 12345 203.0.113.100 443

Phase: 1
Type: UN-NAT
Subtype: static
Result: ALLOW
Config:
object network DMZ_WEB
 nat (dmz,outside) static 203.0.113.100
Additional Information:
NAT divert to egress interface dmz
Untranslate 203.0.113.100/443 to 10.80.30.100/443

Phase: 2
Type: ACCESS-LIST
Subtype: log
Result: ALLOW
Config:
access-group OUTSIDE_IN in interface outside
access-list OUTSIDE_IN extended permit tcp any host 10.80.30.100 eq https 
Additional Information:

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
Type: NAT
Subtype: rpf-check
Result: ALLOW
Config:
object network DMZ_WEB
 nat (dmz,outside) static 203.0.113.100
Additional Information:

Phase: 7
Type: QOS
Subtype: 
Result: ALLOW
Config:
Additional Information:

Phase: 8
Type: NAT
Subtype: per-session
Result: ALLOW
Config:
Additional Information:

Phase: 9
Type: IP-OPTIONS
Subtype: 
Result: ALLOW
Config:
Additional Information:

Phase: 10
Type: FLOW-CREATION
Subtype: 
Result: ALLOW
Config:
Additional Information:
New flow created with id 6, packet dispatched to next module

Result:
input-interface: outside
input-status: up
input-line-status: up
output-interface: dmz
output-status: up
output-line-status: up
Action: allow
```

`OUTSIDE_IN` now has `2` elements, with line `2` permitting `tcp any host 10.80.30.100 eq https`. In `packet-tracer`, Phase `1` (`UN-NAT`), Phase `2` (`ACCESS-LIST`), and Phase `10` (`FLOW-CREATION`) all show `ALLOW`, ending in `Action: allow`.

### Why this matters

`packet-tracer` confirms the firewall now allows the simulated outside HTTPS flow into the DMZ.

## Prove that it's fixed from outside

Repeat the connection test from `OUTSIDE_CLIENT`.

On OUTSIDE_CLIENT:

```
nc -vv -w 5 203.0.113.100 443
```

### What you should see

```text
/ # nc -vv -w 5 203.0.113.100 443
nc: 203.0.113.100 (203.0.113.100:443): Connection refused
sent 0, rcvd 0
```

The result changed from `Operation timed out` to `Connection refused`. That is expected here: nothing is listening on port `443` on `DMZ_WEB`, so once `ASAV1` forwards the packet instead of silently dropping it, the server answers by refusing the port.

### Why this matters

Going from a timeout to `Connection refused` confirms the firewall no longer drops outside HTTPS traffic on its way to `DMZ_WEB`.
