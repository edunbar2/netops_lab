# “The test probes from outside never get a reply”

## See the probe fail from outside

Send a ping from `OUTSIDE_R` to `10.10.20.254` to reproduce the failure before changing the firewall.

On OUTSIDE_R:

```
ping 10.10.20.254
```

### What you should see

(`ping` from a router is explained in “I can’t reach the shared folder on the other side”.)

```text
Sending 5, 100-byte ICMP Echos to 10.10.20.254, timeout is 2 seconds:
.....
Success rate is 0 percent (0/5)
```

This takes about 10 seconds to time out. All five echo requests fail.

### Why this matters

You now have a failing outside test to repeat once the firewall rule is fixed.

## Check the outside ACL

Inspect the ACL rules, see which ACL is bound to `outside`, and trace the same ICMP packet through `ASAV1`.

On ASAV1:

```
show access-list
show running-config access-group
packet-tracer input outside icmp 198.51.100.101 8 0 10.10.20.254
```

### How it works

(`show access-list` is explained in “Users can’t get to the web server in the DMZ”, and `packet-tracer` in *Set up dynamic PAT for outbound ASAv traffic*.)

- `show running-config access-group` shows which access list is attached to each interface and direction (`in` or `out`).

### What you should see

From `show access-list` (cached log flow header lines omitted):

```text
access-list OUTSIDE_IN; 1 elements; name hash: 0xe01d8199
access-list OUTSIDE_IN line 1 extended deny icmp any4 any4 (hitcnt=5) 0xf7f889c5 
```

From `show running-config access-group`:

```text
access-group OUTSIDE_IN in interface outside
```

From `packet-tracer`:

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
found next-hop 10.10.20.254 using egress ifc  dmz

Phase: 3
Type: ACCESS-LIST
Subtype: log
Result: DROP
Config:
access-group OUTSIDE_IN in interface outside
access-list OUTSIDE_IN extended deny icmp any4 any4 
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

All five pings from `OUTSIDE_R` hit line 1 (`hitcnt=5`), and `packet-tracer` shows Phase 3 dropping the echo request on `OUTSIDE_IN`.

### Why this matters

Both the live hit counter and `packet-tracer` confirm the explicit `deny icmp` line in `OUTSIDE_IN` is blocking the test probes.

## Permit the ICMP test traffic

Add a rule permitting ICMP on `OUTSIDE_IN`, remove the `deny icmp` rule, and wait about 30 seconds before verifying.

On ASAV1:

```
configure terminal
access-list OUTSIDE_IN extended permit icmp any any
no access-list OUTSIDE_IN extended deny icmp any4 any4
end
<!-- wait 30 -->
```

### How it works

- `access-list OUTSIDE_IN extended permit icmp any any` appends a permit entry to `OUTSIDE_IN`.
- `no access-list OUTSIDE_IN extended deny icmp any4 any4` deletes the blocking deny line (matching `any4` as `ASAV1` stored it), moving the new permit line up to `line 1`.

### What you should see

The prompt returns to `ASAV1#`. Wait about 30 seconds before verifying.

### Why this matters

Replacing the deny line with a permit line allows the test ICMP probes inbound without removing `OUTSIDE_IN` from the `outside` interface.

## Prove that it’s fixed

Check `show access-list` and re-run `packet-tracer` on `ASAV1`.

On ASAV1:

```
show access-list
packet-tracer input outside icmp 198.51.100.101 8 0 10.10.20.254
```

### What you should see

From `show access-list` (cached log flow header lines omitted):

```text
access-list OUTSIDE_IN; 1 elements; name hash: 0xe01d8199
access-list OUTSIDE_IN line 1 extended permit icmp any any (hitcnt=0) 0x835eb415 
```

(`hitcnt=0` because no live ping has run yet since the change.)

From `packet-tracer`:

```text
Phase: 1
Type: ROUTE-LOOKUP
Subtype: Resolve Egress Interface
Result: ALLOW
Config:
Additional Information:
found next-hop 10.10.20.254 using egress ifc  dmz

Phase: 2
Type: ACCESS-LIST
Subtype: log
Result: ALLOW
Config:
access-group OUTSIDE_IN in interface outside
access-list OUTSIDE_IN extended permit icmp any any 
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
New flow created with id 4, packet dispatched to next module

Result:
input-interface: outside
input-status: up
input-line-status: up
output-interface: dmz
output-status: up
output-line-status: up
Action: allow
```

Your flow `id` may differ. Phase 2 (`ACCESS-LIST`) now allows the packet, and `Result:` reports `Action: allow`.

### Why this matters

`packet-tracer` proves the firewall rule now permits the simulated ICMP flow end to end inside `ASAV1`.

## Prove that it’s fixed from outside

Repeat the ping from `OUTSIDE_R` to `10.10.20.254`.

On OUTSIDE_R:

```
ping 10.10.20.254
```

### What you should see

```text
Sending 5, 100-byte ICMP Echos to 10.10.20.254, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 8/8/9 ms
```

Your round-trip times will vary. All five echo requests succeed.

### Why this matters

Repeating the original outside ping proves real ICMP probe traffic now gets through `ASAV1` and receives replies.
