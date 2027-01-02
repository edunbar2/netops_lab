# “Nobody outside can load our web page”

## See the published server miss traffic

Ping `DMZ_WEB`’s public address (`203.0.113.100`) from `OUTSIDE_CLIENT` to confirm the failure. (`ping` and `-c` are explained in “I can print, but no websites open”.)

On OUTSIDE_CLIENT:

```
ping -c 4 203.0.113.100
```

### What you should see

```text
PING 203.0.113.100 (203.0.113.100): 56 data bytes

--- 203.0.113.100 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

The four pings time out with `100% packet loss` (about 13 seconds).

### Why this matters

This confirms outside traffic sent to `203.0.113.100` gets no answer, and gives you a test to repeat after the fix.

## Check the static NAT object

Check `ASAV1`’s NAT rules, network objects, and access lists, then trace an outside HTTPS request to `203.0.113.100`.

Type these commands on `ASAV1`’s own screen in the lab. Click in the screen to type, and press Enter if it is blank. If the prompt ends in `>`, type `enable` and press Enter, then enter `admin` (the enable password in this lab) so the prompt ends in `#`. Enter one command at a time: long output stops at `<--- More --->`, and pressing Space shows the next page. The screen can’t scroll back, so read each page before you go on.

On ASAV1:

```
show nat
show running-config object
show access-list
packet-tracer input outside tcp 198.51.100.100 12345 203.0.113.100 443
```

### How it works

(Static NAT, real vs mapped addresses, and why ASA access lists match the real IP are explained in *What a firewall does to addresses*. `packet-tracer` is introduced in “Everything local works, but we can’t get out”.)

- `show nat` lists NAT rules by section along with `translate_hits` and `untranslate_hits` counters. Rules defined inside an object appear under `Auto NAT Policies (Section 2)`.
- `show running-config object` displays each network object and its real address (`host` for one IP, or `subnet` with a normal subnet mask).
- In `packet-tracer input outside tcp 198.51.100.100 12345 203.0.113.100 443`, `tcp` is the protocol, `12345` is a sample client source port, and `443` is the HTTPS destination port. `Type: UN-NAT` shows the firewall rewriting the public destination IP to a real inside IP before checking the access list.

### What you should see

From `show nat`:

```text
Auto NAT Policies (Section 2)
1 (dmz) to (outside) source static DMZ_WEB 203.0.113.100 
    translate_hits = 0, untranslate_hits = 5
2 (inside) to (outside) source dynamic INSIDE_NET interface 
    translate_hits = 0, untranslate_hits = 0
```

From `show running-config object`:

```text
object network INSIDE_NET
 subnet 10.80.0.0 255.255.0.0
object network DMZ_WEB
 host 10.80.30.200
```

From `show access-list`:

```text
access-list cached ACL log flows: total 0, denied 0 (deny-flow-max 4096)
            alert-interval 300
access-list OUTSIDE_IN; 2 elements; name hash: 0xe01d8199
access-list OUTSIDE_IN line 1 extended permit tcp any4 host 10.80.30.100 eq https (hitcnt=0) 0x301713f3 
access-list OUTSIDE_IN line 2 extended permit icmp any4 any4 (hitcnt=5) 0xc475488f 
```

From `packet-tracer input outside tcp 198.51.100.100 12345 203.0.113.100 443`:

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
Type: UN-NAT
Subtype: static
Result: ALLOW
Config:
object network DMZ_WEB
 nat (dmz,outside) static 203.0.113.100
Additional Information:
NAT divert to egress interface dmz
Untranslate 203.0.113.100/443 to 10.80.30.200/443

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

- `show nat` shows rule 1 statically mapping `DMZ_WEB` to `203.0.113.100` (`untranslate_hits = 5`; your count may differ).
- `show running-config object` shows `DMZ_WEB` is set to `host 10.80.30.200`, while `OUTSIDE_IN line 1` in `show access-list` permits HTTPS only to `host 10.80.30.100`. (`line 2` permits `icmp any4 any4` with `hitcnt=5`, yet the pings still failed because static NAT sent them to `10.80.30.200` instead of the server.)
- `packet-tracer` confirms it: `Phase: 2` (`UN-NAT`) prints `Untranslate 203.0.113.100/443 to 10.80.30.200/443`, and `Phase: 3` (`ACCESS-LIST`) drops the packet under `Implicit Rule` with `Drop-reason: (acl-drop) Flow is denied by configured rule`.

### Why this matters

Because `DMZ_WEB` points to `10.80.30.200` instead of `10.80.30.100`, static NAT sends inbound traffic to the wrong DMZ address and `OUTSIDE_IN` drops HTTPS.

## Point DMZ_WEB back at the server

Update `object network DMZ_WEB` so it holds the server’s real address, `10.80.30.100`. If `ASAV1` asks about anonymous error reporting the first time you run `configure terminal`, type `N` and press Enter. Wait about 30 seconds after returning to `ASAV1#` before checking.

On ASAV1:

```
configure terminal
object network DMZ_WEB
host 10.80.30.100
end
<!-- wait 30 -->
```

### How it works

Entering `host 10.80.30.100` inside `object network DMZ_WEB` replaces `host 10.80.30.200` while keeping the `nat (dmz,outside) static 203.0.113.100` rule already inside that object.

### What you should see

The prompt returns to `ASAV1#`. Wait about 30 seconds before testing.

### Why this matters

Setting `DMZ_WEB` to `10.80.30.100` lines the static NAT translation back up with both the DMZ web server and `OUTSIDE_IN`.

## Prove that it’s fixed

Verify `DMZ_WEB` and rerun `packet-tracer` on `ASAV1`, then repeat the ping from `OUTSIDE_CLIENT`.

On ASAV1:

```
show running-config object
packet-tracer input outside tcp 198.51.100.100 12345 203.0.113.100 443
```

On OUTSIDE_CLIENT:

```
ping -c 4 203.0.113.100
```

### What you should see

From `show running-config object`:

```text
object network INSIDE_NET
 subnet 10.80.0.0 255.255.0.0
object network DMZ_WEB
 host 10.80.30.100
```

From `packet-tracer input outside tcp 198.51.100.100 12345 203.0.113.100 443`:

```text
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
access-list OUTSIDE_IN extended permit tcp any4 host 10.80.30.100 eq https 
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
New flow created with id 5, packet dispatched to next module

Result:
input-interface: outside
input-status: up
input-line-status: up
output-interface: dmz
output-status: up
output-line-status: up
Action: allow
```

From `ping -c 4 203.0.113.100` on `OUTSIDE_CLIENT`:

```text
PING 203.0.113.100 (203.0.113.100): 56 data bytes
64 bytes from 203.0.113.100: seq=0 ttl=63 time=13.008 ms
64 bytes from 203.0.113.100: seq=1 ttl=63 time=7.964 ms
64 bytes from 203.0.113.100: seq=2 ttl=63 time=7.806 ms
64 bytes from 203.0.113.100: seq=3 ttl=63 time=17.020 ms

--- 203.0.113.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 7.806/11.449/17.020 ms
```

- `DMZ_WEB` now reads `host 10.80.30.100`.
- `packet-tracer` untranslates `203.0.113.100/443` to `10.80.30.100/443`, matches `access-list OUTSIDE_IN extended permit tcp any4 host 10.80.30.100 eq https`, and finishes with `Action: allow` (your flow `id` will differ).
- All four pings from `OUTSIDE_CLIENT` succeed (`0% packet loss`; your round-trip times will differ).

### Why this matters

`packet-tracer` proves HTTPS traffic now reaches `10.80.30.100` through `OUTSIDE_IN`, and the ping confirms outside traffic reaches `DMZ_WEB` and returns.
