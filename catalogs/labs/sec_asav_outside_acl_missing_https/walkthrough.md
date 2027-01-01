# “Our web page only opens from the inside”

## See the HTTPS problem from outside

Test TCP port `443` (HTTPS) on the DMZ web server’s public address (`203.0.113.100`) from `OUTSIDE_CLIENT`. When nothing responds, the command takes about 5 seconds to time out.

On OUTSIDE_CLIENT:

```
nc -vv -w 5 203.0.113.100 443
```

### How it works

(`nc` and `-vv` are explained in “We blocked that traffic, but it still gets through” and “Logging in to AUTO_R1 works, but my tool can’t connect”.)

`-w 5` sets a 5-second timeout so `nc` does not wait indefinitely. Running it without `-z` opens the TCP connection directly.

### What you should see

```text
/ # nc -vv -w 5 203.0.113.100 443
nc: 203.0.113.100 (203.0.113.100:443): Operation timed out
sent 0, rcvd 0
```

`OUTSIDE_CLIENT` receives `Operation timed out` — no reply came back at all.

### Why this matters

A timeout suggests traffic is being silently dropped on the path (such as by a firewall rule) rather than reaching a closed port. You now have a failing outside test to repeat after your fix.

## Check the outside ACL and the static NAT

Check which rules are in `OUTSIDE_IN`, confirm where `OUTSIDE_IN` is applied, inspect the static NAT entry for `DMZ_WEB`, and simulate an outside HTTPS packet on `ASAV1`. These commands need privileged EXEC mode (a prompt ending in `#`).

On ASAV1:

```
show access-list
show running-config access-group
show nat
packet-tracer input outside tcp 198.51.100.100 12345 203.0.113.100 443
```

### How it works

(Firewall security levels and inbound ACLs on a Cisco ASA are explained in “How a firewall decides”.)

- `show access-list` on an ASA prints each access list with its element count, `hitcnt` (matches since the rule was added or cleared), and a trailing hash. Like IOS, an ASA access list ends with an unwritten deny.
- `show running-config access-group` shows which interface and direction each access list is bound to.
- `show nat` lists active NAT rules along with `translate_hits` (real to mapped) and `untranslate_hits` (mapped to real).
- `packet-tracer input outside tcp 198.51.100.100 12345 203.0.113.100 443` traces a simulated TCP packet entering `outside` from `198.51.100.100` (port `12345`) to `203.0.113.100` port `443`, showing each decision phase (`ALLOW` or `DROP`), the final `Action`, and any `Drop-reason`.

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

- `OUTSIDE_IN` has only `1 elements`: `permit icmp any4 any4`. There is no permit rule for TCP port `443`.
- `access-group OUTSIDE_IN in interface outside` confirms `OUTSIDE_IN` filters traffic entering `outside`.
- Rule `1` in `show nat` maps `DMZ_WEB` to `203.0.113.100`, and `untranslate_hits = 3` shows incoming traffic to `203.0.113.100` already hit the static NAT translation.
- In `packet-tracer`, `Phase: 2` (`UN-NAT`) succeeds and untranslates `203.0.113.100/443` to `10.80.30.100/443`. `Phase: 3` (`ACCESS-LIST`) hits `Implicit Rule` and drops the packet (`Action: drop`, `Drop-reason: (acl-drop) Flow is denied by configured rule`).

### Why this matters

Address translation and access permission are separate steps, and on this ASA `UN-NAT` runs **before** the inbound access list is checked. The static NAT rule works; the traffic is dropped because `OUTSIDE_IN` lacks a permit rule for the server’s **real** address (`10.80.30.100`) on TCP port `443`.

## Add the HTTPS permit for the published server

Add an extended permit entry to `OUTSIDE_IN` allowing TCP port `443` from any source to `DMZ_WEB`’s real address (`10.80.30.100`). Wait about 30 seconds after `end` before verifying.

On ASAV1:

```
configure terminal
access-list OUTSIDE_IN extended permit tcp any host 10.80.30.100 eq 443
end
<!-- wait 30 -->
```

### How it works

Because `UN-NAT` translates `203.0.113.100` to `10.80.30.100` before `ACCESS-LIST` runs, the rule must match `host 10.80.30.100` rather than the public address `203.0.113.100`. The ASA displays TCP port `443` as `https` when listing the rule.

### What you should see

```text
ASAV1#configure terminal
ASAV1(config)#access-list OUTSIDE_IN extended permit tcp any host 10.80.30.100 eq 443
ASAV1(config)#end
```

The prompt returns to `ASAV1#`.

### Why this matters

Traffic moving from `outside` (security level `0`) to `dmz` (security level `50`) is denied unless explicitly permitted. Adding this line permits only HTTPS (TCP port `443`) to `10.80.30.100`.

## Prove that it's fixed

Verify the updated `OUTSIDE_IN` list and re-run `packet-tracer` on `ASAV1`, then repeat the `nc` check from `OUTSIDE_CLIENT`.

On ASAV1:

```
show access-list
packet-tracer input outside tcp 198.51.100.100 12345 203.0.113.100 443
```

On OUTSIDE_CLIENT:

```
nc -vv -w 5 203.0.113.100 443
```

### What you should see

From `ASAV1`:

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

From `OUTSIDE_CLIENT`:

```text
/ # nc -vv -w 5 203.0.113.100 443
nc: 203.0.113.100 (203.0.113.100:443): Connection refused
sent 0, rcvd 0
```

- `OUTSIDE_IN` now has `2 elements`, including `line 2 extended permit tcp any host 10.80.30.100 eq https (hitcnt=0)`. The counter is still `0` because you have not retried `nc` yet.
- `packet-tracer` now runs `UN-NAT` (`Phase: 1`), matches the new `OUTSIDE_IN` rule in `Phase: 2` (`Result: ALLOW`), creates a flow in `Phase: 10`, and ends with `Action: allow`.
- On `OUTSIDE_CLIENT`, `nc` now prints `Connection refused` where it printed `Operation timed out` before. That means the firewall now lets the traffic through to `DMZ_WEB` — it does **not** mean a web page loads, because nothing is listening on port `443` on `DMZ_WEB` in this lab.

### Why this matters

Adding `access-list OUTSIDE_IN extended permit tcp any host 10.80.30.100 eq 443` fixed the policy drop: `packet-tracer` flipped from `Action: drop` to `Action: allow`, and `OUTSIDE_CLIENT` moved from a silent timeout to an immediate `Connection refused` reply through the firewall.
