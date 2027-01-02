# “The rules we added for outside traffic do nothing”

## See the problem from outside

Before changing anything, try to reach the published HTTPS port (`443`) on `203.0.113.100` from `OUTSIDE_CLIENT`.

On OUTSIDE_CLIENT:

```
nc -vv -w 5 203.0.113.100 443
```

### How it works

(`nc` is explained in “We blocked that traffic, but it still gets through”.)

- `-vv` turns on extra-verbose output so `nc` also reports how many bytes were sent and received (`sent 0, rcvd 0`).
- `-w 5` waits up to `5` seconds for a reply before giving up.

### What you should see

```text
nc: 203.0.113.100 (203.0.113.100:443): Operation timed out
sent 0, rcvd 0
```

The command waits 5 seconds and prints `Operation timed out`, with `0` bytes sent and `0` received. No reply comes back—what you typically see when a firewall silently drops a packet.

### Why this matters

You now have a failing test from an outside client to compare against after your fix.

## Check where OUTSIDE_IN is applied

On `ASAV1`, check which interface uses `OUTSIDE_IN`, inspect the access lists, and trace a simulated HTTPS packet from `outside`.

On ASAV1:

```
show running-config access-group
show access-list
packet-tracer input outside tcp 198.51.100.100 12345 203.0.113.100 443
```

### How it works

(ASA security levels are explained in the lesson *How a firewall decides*, static NAT and matching real IP addresses in *What a firewall does to addresses*, and access-list rules and `in`/`out` direction in “We blocked that traffic, but it still gets through”.)

- `show running-config access-group` lists which access list is attached to each ASA interface and direction, written as `access-group <name> in interface <interface>`. Unlike IOS (`ip access-group`), ASA leaves off `ip` and puts `interface` before the interface name.
- `show access-list` shows every ACL on the firewall with its line numbers, hit counts (`hitcnt=...`), and hashes. On ASA, `any4` means any IPv4 address, and `eq https` means TCP port `443`.
- `packet-tracer` walks a simulated packet through every firewall check without sending live traffic:
  - `input outside` says the packet enters the `outside` interface.
  - `tcp 198.51.100.100 12345 203.0.113.100 443` sets the protocol (`tcp`), outside source address and port (`198.51.100.100` port `12345`), and destination address and port (`203.0.113.100` port `443`).
  - Each `Phase:` shows one step of the decision, and the final `Result:` block gives the outcome (`Action: allow` or `Action: drop`).

### What you should see

From `show running-config access-group`:

```text
access-group OUTSIDE_IN in interface inside
access-group DMZ_IN in interface dmz
```

From `show access-list`:

```text
...
access-list OUTSIDE_IN; 2 elements; name hash: 0xe01d8199
access-list OUTSIDE_IN line 1 extended permit tcp any4 host 10.150.30.100 eq https (hitcnt=0) 0x635f11fa
```

From `packet-tracer input outside tcp 198.51.100.100 12345 203.0.113.100 443`:

```text
...
Phase: 2
Type: UN-NAT
...
Config:
object network DMZ_WEB
...
NAT divert to egress interface dmz
Untranslate 203.0.113.100/443 to 10.150.30.100/443
...
Phase: 4
Type: ACCESS-LIST
...
Result: DROP
Config:
Implicit Rule
...
Result:
...
Action: drop
Drop-reason: (acl-drop) Flow is denied by configured rule
```

- `OUTSIDE_IN` line `1` already permits TCP traffic from `any4` to the real address `10.150.30.100` on `https` (port `443`), yet its `hitcnt` is `0`. Leave `OUTSIDE_IN` and `DMZ_IN` as they are.
- `show running-config access-group` shows the fault: `OUTSIDE_IN` is attached `in interface inside` instead of `outside`.
- In `packet-tracer`, Phase `2` (`UN-NAT`) successfully untranslates `203.0.113.100/443` to `10.150.30.100/443` toward egress interface `dmz` via `object network DMZ_WEB`. Then Phase `4` (`ACCESS-LIST`) hits `Config: Implicit Rule` and drops the packet because no inbound IP access list is bound to `outside`.

### Why this matters

An access list does nothing for traffic entering `outside` unless it is bound to `outside`. Because `OUTSIDE_IN` sits on `inside`, the firewall evaluates the implicit deny instead and drops every incoming HTTPS request.

## Apply OUTSIDE_IN to the outside interface

Detach `OUTSIDE_IN` from `inside` and bind it inbound on `outside`. Wait about 30 seconds before you check.

On ASAV1:

```
configure terminal
no access-group OUTSIDE_IN in interface inside
access-group OUTSIDE_IN in interface outside
end
<!-- wait 30 -->
```

### How it works

(Configuration levels, `no`, and `end` are explained in “I can’t reach the shared folder on the other side”.)

- `no access-group OUTSIDE_IN in interface inside` removes the binding from `inside` without deleting the `OUTSIDE_IN` rules.
- `access-group OUTSIDE_IN in interface outside` applies those same rules inbound on `outside`, where traffic from the internet enters `ASAV1`.

### What you should see

The prompt changes to `ASAV1(config)#` and returns to `ASAV1#` after `end`.

### Why this matters

Moving the binding puts the right policy on the right interface and stops `OUTSIDE_IN` from sitting on `inside` where it does not belong.

## Prove that it's fixed

Verify the new `access-group` binding and rerun `packet-tracer` on `ASAV1`.

On ASAV1:

```
show running-config access-group
packet-tracer input outside tcp 198.51.100.100 12345 203.0.113.100 443
```

### What you should see

From `show running-config access-group`:

```text
access-group OUTSIDE_IN in interface outside
access-group DMZ_IN in interface dmz
```

From `packet-tracer input outside tcp 198.51.100.100 12345 203.0.113.100 443`:

```text
Phase: 1
Type: UN-NAT
...
Untranslate 203.0.113.100/443 to 10.150.30.100/443
...
Phase: 2
Type: ACCESS-LIST
...
Result: ALLOW
Config:
access-group OUTSIDE_IN in interface outside
access-list OUTSIDE_IN extended permit tcp any4 host 10.150.30.100 eq https
...
Result:
...
Action: allow
```

`OUTSIDE_IN` is now bound `in interface outside`. In `packet-tracer`, Phase `1` (`UN-NAT`) untranslates the destination to `10.150.30.100/443`, Phase `2` (`ACCESS-LIST`) matches `OUTSIDE_IN` and returns `ALLOW`, and the final `Result:` shows `Action: allow`.

### Why this matters

`packet-tracer` confirms both NAT and the inbound ACL now permit outside HTTPS traffic to `DMZ_WEB`.

## Prove that it's fixed from outside

Repeat the `nc` test from `OUTSIDE_CLIENT`.

On OUTSIDE_CLIENT:

```
nc -vv -w 5 203.0.113.100 443
```

### What you should see

```text
nc: 203.0.113.100 (203.0.113.100:443): Connection refused
sent 0, rcvd 0
```

Before the fix, `nc` waited 5 seconds and said `Operation timed out` because `ASAV1` dropped the packet. Now it says `Connection refused`. That means the packet gets through the firewall to `DMZ_WEB`, and nothing answers on port `443`.

### Why this matters

Seeing `Connection refused` instead of `Operation timed out` proves from outside the firewall that the policy is no longer blocking port `443`—there is simply no web service listening on `DMZ_WEB` to answer the connection.
