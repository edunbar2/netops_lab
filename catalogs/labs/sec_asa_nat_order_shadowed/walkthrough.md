# “When our server connects out, it shows a different address”

## Check the NAT order on the firewall

List `ASAV1`’s NAT rules in detail, inspect its network objects, and trace an outbound HTTPS connection from `DMZ_WEB` (`10.150.30.100`) to `198.51.100.100`.

Type these commands on `ASAV1`’s own screen in the lab. Click in the screen to type, and press Enter if it is blank. If the prompt ends in `>`, type `enable` and press Enter, then enter `admin` (the enable password in this lab) so the prompt ends in `#`. Enter one command at a time: long output stops at `<--- More --->`, and pressing Space shows the next page. The screen can’t scroll back, so read each page before you go on.

On ASAV1:

```
show nat detail
show running-config object
packet-tracer input dmz tcp 10.150.30.100 12345 198.51.100.100 443
```

### How it works

(ASA NAT sections and rule shadowing are explained in *What a firewall does to addresses*. `packet-tracer` is introduced in “Everything local works, but we can’t get out” and “Nobody outside can load our web page”.)

- Adding `detail` to `show nat` prints `Source - Origin` and `Translated` (plus `Destination` lines for manual rules) under each entry, so you can see every address range a rule matches without looking up each object.

### What you should see

From `show nat detail`:

```text
Manual NAT Policies (Section 1)
1 (dmz) to (partner) source static DMZ_TO_PARTNER_NO_NAT DMZ_TO_PARTNER_NO_NAT  destination static PARTNER_APP PARTNER_APP no-proxy-arp route-lookup
    translate_hits = 0, untranslate_hits = 0
    Source - Origin: 10.150.30.0/24, Translated: 10.150.30.0/24
    Destination - Origin: 10.150.40.100/32, Translated: 10.150.40.100/32
2 (dmz) to (outside) source dynamic INSIDE_NET interface 
    translate_hits = 0, untranslate_hits = 0
    Source - Origin: 10.150.0.0/16, Translated: 203.0.113.2/30

Auto NAT Policies (Section 2)
1 (dmz) to (outside) source static DMZ_WEB 203.0.113.100 
    translate_hits = 0, untranslate_hits = 0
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

From `packet-tracer input dmz tcp 10.150.30.100 12345 198.51.100.100 443`:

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
Type: ACCESS-LIST
Subtype: log
Result: ALLOW
Config:
access-group DMZ_IN in interface dmz
access-list DMZ_IN extended permit tcp host 10.150.30.100 any4 eq https 
Additional Information:

Phase: 4
Type: NAT
Subtype: 
Result: ALLOW
Config:
nat (dmz,outside) source dynamic INSIDE_NET interface
Additional Information:
Dynamic translate 10.150.30.100/12345 to 203.0.113.2/12345

Phase: 5
Type: NAT
Subtype: per-session
Result: ALLOW
Config:
Additional Information:

Phase: 6
Type: IP-OPTIONS
Subtype: 
Result: ALLOW
Config:
Additional Information:

Phase: 7
Type: QOS
Subtype: 
Result: ALLOW
Config:
Additional Information:

Phase: 8
Type: NAT
Subtype: rpf-check
Result: ALLOW
Config:
nat (dmz,outside) source dynamic INSIDE_NET interface
Additional Information:

Phase: 9
Type: QOS
Subtype: 
Result: ALLOW
Config:
Additional Information:

Phase: 10
Type: NAT
Subtype: per-session
Result: ALLOW
Config:
Additional Information:

Phase: 11
Type: IP-OPTIONS
Subtype: 
Result: ALLOW
Config:
Additional Information:

Phase: 12
Type: FLOW-CREATION
Subtype: 
Result: ALLOW
Config:
Additional Information:
New flow created with id 7, packet dispatched to next module

Result:
input-interface: dmz
input-status: up
input-line-status: up
output-interface: outside
output-status: up
output-line-status: up
Action: allow
```

- Under `Manual NAT Policies (Section 1)`, rule 2 matches `dmz` to `outside` from `INSIDE_NET` (`10.150.0.0/16`) and translates it to `203.0.113.2`. Leave rule 1 alone—it is the no-NAT exemption between `dmz` and `partner`.
- Under `Auto NAT Policies (Section 2)`, rule 1 matches `DMZ_WEB` (`10.150.30.100/32`) and translates it to `203.0.113.100`. Because Section 1 runs before Section 2, the broad manual rule shadows `DMZ_WEB`’s static rule.
- `packet-tracer` ends with `Action: allow`, so the real evidence is `Phase: 4`: `Dynamic translate 10.150.30.100/12345 to 203.0.113.2/12345` using `nat (dmz,outside) source dynamic INSIDE_NET interface` (your flow `id` will differ).

### Why this matters

Every outbound connection from `DMZ_WEB` matches the Section 1 dynamic rule first, so remote servers see `203.0.113.2` instead of `DMZ_WEB`’s own public address (`203.0.113.100`).

## Remove the manual dynamic NAT rule for the DMZ

Delete the shadowing rule in Section 1. If `ASAV1` asks about anonymous error reporting the first time you run `configure terminal`, type `N` and press Enter. Wait about 30 seconds after returning to `ASAV1#` before checking.

On ASAV1:

```
configure terminal
no nat (dmz,outside) source dynamic INSIDE_NET interface
end
<!-- wait 30 -->
```

### How it works

Putting `no` in front of the manual rule removes only that Section 1 entry. The `dmz` to `partner` no-NAT exemption in Section 1 and the `inside` to `outside` dynamic rule in Section 2 stay in place.

### What you should see

The prompt returns to `ASAV1#`. Wait about 30 seconds before testing.

### Why this matters

Without the broad manual rule in Section 1, outbound traffic from `DMZ_WEB` falls through to Section 2 and matches its static rule.

## Prove that it’s fixed

Run `show nat detail` and `packet-tracer` again on `ASAV1`.

On ASAV1:

```
show nat detail
packet-tracer input dmz tcp 10.150.30.100 12345 198.51.100.100 443
```

### What you should see

From `show nat detail`:

```text
Manual NAT Policies (Section 1)
1 (dmz) to (partner) source static DMZ_TO_PARTNER_NO_NAT DMZ_TO_PARTNER_NO_NAT  destination static PARTNER_APP PARTNER_APP no-proxy-arp route-lookup
    translate_hits = 0, untranslate_hits = 0
    Source - Origin: 10.150.30.0/24, Translated: 10.150.30.0/24
    Destination - Origin: 10.150.40.100/32, Translated: 10.150.40.100/32

Auto NAT Policies (Section 2)
1 (dmz) to (outside) source static DMZ_WEB 203.0.113.100 
    translate_hits = 0, untranslate_hits = 0
    Source - Origin: 10.150.30.100/32, Translated: 203.0.113.100/32
2 (partner) to (outside) source static PARTNER_APP 203.0.113.110 
    translate_hits = 0, untranslate_hits = 0
    Source - Origin: 10.150.40.100/32, Translated: 203.0.113.110/32
3 (inside) to (outside) source dynamic INSIDE_NET interface 
    translate_hits = 0, untranslate_hits = 0
    Source - Origin: 10.150.0.0/16, Translated: 203.0.113.2/30
```

From `packet-tracer input dmz tcp 10.150.30.100 12345 198.51.100.100 443`:

```text
Phase: 1
Type: ROUTE-LOOKUP
Subtype: Resolve Egress Interface
Result: ALLOW
Config:
Additional Information:
found next-hop 203.0.113.1 using egress ifc  outside

Phase: 2
Type: ACCESS-LIST
Subtype: log
Result: ALLOW
Config:
access-group DMZ_IN in interface dmz
access-list DMZ_IN extended permit tcp host 10.150.30.100 any4 eq https 
Additional Information:

Phase: 3
Type: NAT
Subtype: 
Result: ALLOW
Config:
object network DMZ_WEB
 nat (dmz,outside) static 203.0.113.100
Additional Information:
Static translate 10.150.30.100/12345 to 203.0.113.100/12345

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
New flow created with id 8, packet dispatched to next module

Result:
input-interface: dmz
input-status: up
input-line-status: up
output-interface: outside
output-status: up
output-line-status: up
Action: allow
```

- `Manual NAT Policies (Section 1)` now holds only the `dmz` to `partner` no-NAT rule.
- In `packet-tracer`, `Phase: 3` (`NAT`) now matches `object network DMZ_WEB` / `nat (dmz,outside) static 203.0.113.100` and prints `Static translate 10.150.30.100/12345 to 203.0.113.100/12345` (your flow `id` will differ).

### Why this matters

`packet-tracer` proves outbound connections from `DMZ_WEB` are now translated to `203.0.113.100` instead of `203.0.113.2`, matching its published address.
