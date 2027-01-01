# “Users can’t get to the web server in the DMZ”

## See traffic from inside to the DMZ fail

Test TCP port `443` on `10.80.30.100` from `USER_PC`, then simulate the same flow through `ASAV1` with `packet-tracer`.

On USER_PC:

```
nc -vv -w 5 10.80.30.100 443
```

On ASAV1:

```
packet-tracer input inside tcp 10.80.99.100 12345 10.80.30.100 443
```

### How it works

(`nc` and `-w` are explained in “We blocked that traffic, but it still gets through”, and `packet-tracer` in *Set up dynamic PAT for outbound ASAv traffic*.)

- `-vv` turns on extra-verbose output in `nc` so it prints the exact failure reason and byte counts (`sent 0, rcvd 0`).
- In `packet-tracer`, `tcp 10.80.99.100 12345 10.80.30.100 443` simulates a TCP packet from source port `12345` to destination port `443`. Each `Phase:` shows one firewall check, ending with `Action:` and `Drop-reason:`.

### What you should see

From `USER_PC` (takes about 5 seconds to time out):

```text
nc: 10.80.30.100 (10.80.30.100:443): Operation timed out
sent 0, rcvd 0
```

From `ASAV1`:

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
found next-hop 10.80.30.100 using egress ifc  dmz

Phase: 3
Type: ACCESS-LIST
Subtype: 
Result: DROP
Config:
Implicit Rule
Additional Information:

Result:
input-interface: inside
input-status: up
input-line-status: up
output-interface: dmz
output-status: up
output-line-status: up
Action: drop
Drop-reason: (acl-drop) Flow is denied by configured rule
```

`Operation timed out` means no reply came back at all. In `packet-tracer`, Phase 2 resolves the exit interface to `dmz`, and Phase 3 drops the packet on `Implicit Rule`—not a named access list line.

### Why this matters

An `Implicit Rule` drop between `inside` and `dmz` points to interface security levels rather than an explicit ACL entry.

## Check the interface levels

Check the name and security level of every interface on `ASAV1`, along with the configured access lists and NAT rules.

On ASAV1:

```
show nameif
show access-list
show nat
```

### How it works

(`show nat` is explained in *Set up dynamic PAT for outbound ASAv traffic*, and ASA security levels in the lesson *How a firewall decides*.)

- `show nameif` lists each ASA interface, its logical `Name`, and its `Security` level (`0` to `100`).
- On Cisco ASAv, `show access-list` (singular, unlike IOS `show access-lists`) prints each named ACL, its element count, line numbers, `(hitcnt=...)`, and hashes. `any4` means any IPv4 address.

### What you should see

From `show nameif`:

```text
Interface                Name                     Security
GigabitEthernet0/1       outside                    0
GigabitEthernet0/2       inside                   100
GigabitEthernet0/3       dmz                      100
```

From `show access-list` (cached log flow header lines omitted):

```text
access-list OUTSIDE_IN; 2 elements; name hash: 0xe01d8199
access-list OUTSIDE_IN line 1 extended permit tcp any4 host 10.80.30.100 eq https (hitcnt=0) 0x301713f3 
access-list OUTSIDE_IN line 2 extended permit icmp any4 any4 (hitcnt=0) 0xc475488f 
```

From `show nat`:

```text
Auto NAT Policies (Section 2)
1 (dmz) to (outside) source static DMZ_WEB 203.0.113.100 
    translate_hits = 0, untranslate_hits = 0
2 (inside) to (outside) source dynamic INSIDE_NET interface 
    translate_hits = 0, untranslate_hits = 0
```

Both `inside` and `dmz` are set to security level `100`. `OUTSIDE_IN` and both NAT rules are for `outside`, so they do not explain the drop between `inside` and `dmz`.

### Why this matters

By default, a Cisco ASA blocks traffic between two interfaces with the same security level (`100` to `100`). Setting `dmz` to `100` breaks the trust boundary between `inside` and the DMZ and triggers the implicit drop you just saw.

## Restore the DMZ security level to 50

Change `GigabitEthernet0/3` (`dmz`) back to security level `50`, then wait about 30 seconds before testing.

On ASAV1:

```
configure terminal
interface GigabitEthernet0/3
security-level 50
end
<!-- wait 30 -->
```

### How it works

- `security-level 50` places the `dmz` zone above `outside` (`0`) and below `inside` (`100`).

### What you should see

The prompt returns to `ASAV1#`. Wait about 30 seconds before testing.

### Why this matters

With `inside` at `100` and `dmz` at `50`, the ASA allows traffic from `inside` to `dmz` by default while still blocking unsolicited connections initiated from `dmz` toward `inside`.

## Prove that it’s fixed

Repeat the `nc` test from `USER_PC`, then confirm the updated level and `packet-tracer` result on `ASAV1`.

On USER_PC:

```
nc -vv -w 5 10.80.30.100 443
```

On ASAV1:

```
show nameif
packet-tracer input inside tcp 10.80.99.100 12345 10.80.30.100 443
```

### What you should see

From `USER_PC`:

```text
nc: 10.80.30.100 (10.80.30.100:443): Connection refused
sent 0, rcvd 0
```

Changing from `Operation timed out` to `Connection refused` shows the firewall now passes the packet to `10.80.30.100`. No web server is listening on port `443` in this lab, so the host actively refuses the connection instead of the firewall dropping it silently.

From `show nameif`:

```text
Interface                Name                     Security
GigabitEthernet0/1       outside                    0
GigabitEthernet0/2       inside                   100
GigabitEthernet0/3       dmz                       50
```

From `packet-tracer`:

```text
Phase: 1
Type: ROUTE-LOOKUP
Subtype: Resolve Egress Interface
Result: ALLOW
Config:
Additional Information:
found next-hop 10.80.30.100 using egress ifc  dmz

Phase: 2
Type: NAT
Subtype: per-session
Result: ALLOW
Config:
Additional Information:

Phase: 3
Type: IP-OPTIONS
Subtype: 
Result: ALLOW
Config:
Additional Information:

Phase: 4
Type: QOS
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
Subtype: per-session
Result: ALLOW
Config:
Additional Information:

Phase: 7
Type: IP-OPTIONS
Subtype: 
Result: ALLOW
Config:
Additional Information:

Phase: 8
Type: FLOW-CREATION
Subtype: 
Result: ALLOW
Config:
Additional Information:
New flow created with id 7, packet dispatched to next module

Result:
input-interface: inside
input-status: up
input-line-status: up
output-interface: dmz
output-status: up
output-line-status: up
Action: allow
```

Your flow `id` may differ. Every phase now reports `ALLOW`, and `Action: allow` confirms the flow is created.

### Why this matters

Both the live `nc` response and `packet-tracer` confirm `inside` can now reach the DMZ server across `ASAV1`, with `dmz` properly separated at security level `50`.
