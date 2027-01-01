# “Customers can’t open our website from outside”

## See the HTTPS problem from outside

Try opening TCP port `443` on the published address `203.0.113.100` from `OUTSIDE_CLIENT`.

On OUTSIDE_CLIENT:

```
nc -vv -w 5 203.0.113.100 443
```

### How it works

(`nc -vz -w 3` is explained in “We blocked that traffic, but it still gets through”.)

- `-vv` turns on extra-verbose output so you can see the connection result and the `sent`/`rcvd` byte counts.
- `-w 5` gives the connection attempt up to 5 seconds before timing out.

### What you should see

```text
nc: 203.0.113.100 (203.0.113.100:443): Operation timed out
sent 0, rcvd 0
```

The attempt hangs for 5 seconds and ends with `Operation timed out`, with `sent 0, rcvd 0`.

### Why this matters

A timeout means no reply came back at all, which on a firewall usually points to packets being dropped silently along the path.

## Look at the outside ACL, NAT, and packet path

Inspect the firewall’s access lists, NAT rules, network objects, and simulated decision path for an inbound HTTPS packet on `ASAV1`.

On ASAV1:

```
show access-list
show nat detail
show running-config object
packet-tracer input outside tcp 198.51.100.100 12345 203.0.113.100 443
```

### How it works

(Static NAT, real versus mapped IP addresses, NAT sections, and why an ASA checks access lists against the real IP are explained in the lesson *What a firewall does to addresses*.)

- `show access-list` prints every ASA access list with `line` numbers, the protocol and ports (`eq https` is port `443`), and `hitcnt`, which counts live packet matches. `any4` matches any IPv4 address.
- `show nat detail` lists Manual NAT (Section 1) and Auto NAT (Section 2) rules along with `translate_hits`, `untranslate_hits`, and the `Origin` (real) and `Translated` (mapped) addresses.
- `show running-config object` shows which host IP or subnet each object name stands for.
- `packet-tracer input outside tcp 198.51.100.100 12345 203.0.113.100 443` simulates an inbound TCP packet from `198.51.100.100` port `12345` to `203.0.113.100` port `443` entering `outside`, printing each `Phase:` decision and the final `Result:`. It does not increment `hitcnt`.

### What you should see

From `show access-list`:

```text
access-list cached ACL log flows: total 0, denied 0 (deny-flow-max 4096)
            alert-interval 300
access-list OUTSIDE_IN; 2 elements; name hash: 0xe01d8199
access-list OUTSIDE_IN line 1 extended permit tcp any4 host 203.0.113.100 eq https (hitcnt=0) 0xad6e7665 
access-list OUTSIDE_IN line 2 extended permit tcp any4 host 10.150.40.100 eq 8443 (hitcnt=0) 0xccf75493 
access-list DMZ_IN; 2 elements; name hash: 0x229557de
access-list DMZ_IN line 1 extended permit tcp host 10.150.30.100 host 10.150.40.100 eq 8443 (hitcnt=0) 0x7709900b 
access-list DMZ_IN line 2 extended deny ip any4 any4 log informational interval 300 (hitcnt=0) 0x729880c5 
```

From `show nat detail`:

```text
Manual NAT Policies (Section 1)
1 (dmz) to (partner) source static DMZ_TO_PARTNER_NO_NAT DMZ_TO_PARTNER_NO_NAT  destination static PARTNER_APP PARTNER_APP no-proxy-arp route-lookup
    translate_hits = 0, untranslate_hits = 0
    Source - Origin: 10.150.30.0/24, Translated: 10.150.30.0/24
    Destination - Origin: 10.150.40.100/32, Translated: 10.150.40.100/32

Auto NAT Policies (Section 2)
1 (dmz) to (outside) source static DMZ_WEB 203.0.113.100 
    translate_hits = 0, untranslate_hits = 3
    Source - Origin: 10.150.30.100/32, Translated: 203.0.113.100/32
2 (partner) to (outside) source static PARTNER_APP 203.0.113.110 
    translate_hits = 0, untranslate_hits = 0
    Source - Origin: 10.150.40.100/32, Translated: 203.0.113.110/32
3 (inside) to (outside) source dynamic INSIDE_NET interface 
    translate_hits = 0, untranslate_hits = 0
    Source - Origin: 10.150.0.0/16, Translated: 203.0.113.2/30
```

From `show running-config object`:

```text
object network INSIDE_NET
 subnet 10.150.0.0 255.255.0.0
object network DMZ_WEB
 host 10.150.30.100
object network PARTNER_APP
 host 10.150.40.100
object network DMZ_TO_PARTNER_NO_NAT
 subnet 10.150.30.0 255.255.255.0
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
Untranslate 203.0.113.100/443 to 10.150.30.100/443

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

`OUTSIDE_IN` line 1 permits the mapped public address `203.0.113.100` and has `hitcnt=0`, while `show nat detail` shows `untranslate_hits = 3` for `DMZ_WEB` (`Origin: 10.150.30.100/32`, `Translated: 203.0.113.100/32`). In `packet-tracer`, Phase 2 untranslates `203.0.113.100/443` to `10.150.30.100/443`, and then Phase 3 drops the packet at the `Implicit Rule` (`Drop-reason: (acl-drop)`).

### Why this matters

By the time the ASA checks `OUTSIDE_IN`, the destination address has already changed from `203.0.113.100` to `10.150.30.100`, so a rule matching `203.0.113.100` never matches.

## Permit the real address of DMZ_WEB

Remove the rule for the public address `203.0.113.100` and add a rule permitting TCP port `443` to `DMZ_WEB`’s real address, `10.150.30.100`. Wait about 30 seconds before checking.

On ASAV1:

```
configure terminal
no access-list OUTSIDE_IN extended permit tcp any4 host 203.0.113.100 eq 443
access-list OUTSIDE_IN extended permit tcp any host 10.150.30.100 eq 443
end
<!-- wait 30 -->
```

### How it works

- `no access-list OUTSIDE_IN extended permit tcp any4 host 203.0.113.100 eq 443` removes the broken line matching the mapped address.
- `access-list OUTSIDE_IN extended permit tcp any host 10.150.30.100 eq 443` appends a rule matching the real DMZ address at the end of `OUTSIDE_IN` (because no line number is given). Here it lands on line `2`, after the non-overlapping port `8443` rule.

### What you should see

The prompt returns to `ASAV1#`. Wait about 30 seconds before running the next commands.

### Why this matters

Matching the server’s real address lets the inbound rule fire right after the ASA untranslates the destination.

## Prove that it’s fixed

Check `OUTSIDE_IN` and rerun the same `packet-tracer` test on `ASAV1`.

On ASAV1:

```
show access-list
packet-tracer input outside tcp 198.51.100.100 12345 203.0.113.100 443
```

### What you should see

From `show access-list`:

```text
access-list cached ACL log flows: total 0, denied 0 (deny-flow-max 4096)
            alert-interval 300
access-list OUTSIDE_IN; 2 elements; name hash: 0xe01d8199
access-list OUTSIDE_IN line 1 extended permit tcp any4 host 10.150.40.100 eq 8443 (hitcnt=0) 0xccf75493 
access-list OUTSIDE_IN line 2 extended permit tcp any host 10.150.30.100 eq https (hitcnt=0) 0xf4b9b320 
access-list DMZ_IN; 2 elements; name hash: 0x229557de
access-list DMZ_IN line 1 extended permit tcp host 10.150.30.100 host 10.150.40.100 eq 8443 (hitcnt=0) 0x7709900b 
access-list DMZ_IN line 2 extended deny ip any4 any4 log informational interval 300 (hitcnt=0) 0x729880c5 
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
Untranslate 203.0.113.100/443 to 10.150.30.100/443

Phase: 2
Type: ACCESS-LIST
Subtype: log
Result: ALLOW
Config:
access-group OUTSIDE_IN in interface outside
access-list OUTSIDE_IN extended permit tcp any host 10.150.30.100 eq https 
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

`OUTSIDE_IN` line 2 now permits `any host 10.150.30.100 eq https` (still `hitcnt=0` because no live traffic has run since the change). In `packet-tracer`, Phase 1 runs `UN-NAT` to `10.150.30.100/443`, Phase 2 matches `OUTSIDE_IN` and reports `ALLOW`, Phases 3 through 10 pass, and `Result:` reports `Action: allow`.

### Why this matters

The simulated flow now passes the access list and creates a session toward the DMZ instead of being dropped.

## Prove that it’s fixed from outside

Test TCP port `443` on `203.0.113.100` from `OUTSIDE_CLIENT` again.

On OUTSIDE_CLIENT:

```
nc -vv -w 5 203.0.113.100 443
```

### What you should see

```text
nc: 203.0.113.100 (203.0.113.100:443): Connection refused
sent 0, rcvd 0
```

Instead of `Operation timed out`, `OUTSIDE_CLIENT` gets `Connection refused` right away.

### Why this matters

Because no web service is listening on port `443` on `DMZ_WEB`, `Connection refused` means the packet made it through `ASAV1`, reached `DMZ_WEB`, and `DMZ_WEB` answered with a refusal—proving the firewall is no longer dropping the traffic.
