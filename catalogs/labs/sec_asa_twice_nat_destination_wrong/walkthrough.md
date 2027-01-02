# “Traffic gets through, but the check shows no rule applied”

## Check the no-translation rule

Traffic from `DMZ_WEB` (`10.150.30.100`) to `PARTNER_APP` (`10.150.40.100`) on TCP port `8443` already gets through in this lab, so no failed ping or connection shows the fault. The problem appears only in `ASAV1`’s NAT table and `packet-tracer` output.

Inspect `ASAV1`’s NAT rules in detail, list its network objects, and trace a TCP packet from `DMZ_WEB` (`10.150.30.100`) to `PARTNER_APP` (`10.150.40.100`) on port `8443`.

On ASAV1:

```
show nat detail
show running-config object
packet-tracer input dmz tcp 10.150.30.100 12345 10.150.40.100 8443
```

### How it works

(ASA NAT sections are explained in *What a firewall does to addresses*. `show nat detail` is explained in “When our server connects out, it shows a different address”, `show running-config object` in “Everything local works, but we can’t get out”, and `packet-tracer` in “Everything local works, but we can’t get out” and “Nobody outside can load our web page”.)

- A Manual NAT (Section 1) rule with both `source static` and `destination static` is a **twice NAT** rule: it checks both the source and the destination together, and **both** must match. Setting the origin and translated objects to the same object creates a no-translation (identity NAT) exemption.
- `no-proxy-arp` stops the firewall from answering ARP requests on behalf of the translated addresses, and `route-lookup` tells it to pick the egress interface from the routing table.
- In `packet-tracer`, a `NAT` phase with `Subtype: per-session` and an empty `Config:` does **not** mean a manual rule matched. When a static twice-NAT rule applies, `packet-tracer` prints `UN-NAT` with `Untranslate ...` and `NAT` with `Static translate ...`.

### What you should see

From `show nat detail`:

```text
Manual NAT Policies (Section 1)
1 (dmz) to (partner) source static DMZ_TO_PARTNER_NO_NAT DMZ_TO_PARTNER_NO_NAT  destination static DMZ_WEB DMZ_WEB no-proxy-arp route-lookup
...
    Destination - Origin: 10.150.30.100/32, Translated: 10.150.30.100/32
```

From `show running-config object`:

```text
object network DMZ_WEB
 host 10.150.30.100
object network PARTNER_APP
 host 10.150.40.100
```

From `packet-tracer input dmz tcp 10.150.30.100 12345 10.150.40.100 8443`:

```text
Phase: 4
Type: NAT
Subtype: per-session
Result: ALLOW
Config:
Additional Information:
```

Rule 1 in `Manual NAT Policies (Section 1)` lists `destination static DMZ_WEB DMZ_WEB` (`10.150.30.100/32`) instead of `PARTNER_APP` (`10.150.40.100/32`). Because of that, the `NAT` phases in `packet-tracer` only say `per-session`, and there is no `UN-NAT` or `Static translate` line anywhere, even though it ends with `Action: allow`.

### Why this matters

The no-translation rule never matches traffic headed to `PARTNER_APP` (`10.150.40.100`), even though the packet is still allowed.

## Replace the rule so its destination is PARTNER_APP

Remove the wrong manual NAT rule and add the corrected one naming `PARTNER_APP` as the destination. Wait about 30 seconds after `end` before checking.

On ASAV1:

```
configure terminal
no nat (dmz,partner) source static DMZ_TO_PARTNER_NO_NAT DMZ_TO_PARTNER_NO_NAT destination static DMZ_WEB DMZ_WEB no-proxy-arp route-lookup
nat (dmz,partner) source static DMZ_TO_PARTNER_NO_NAT DMZ_TO_PARTNER_NO_NAT destination static PARTNER_APP PARTNER_APP no-proxy-arp route-lookup
end
<!-- wait 30 -->
```

### How it works

(`no nat (dmz,partner) ...` is explained in “When our server connects out, it shows a different address”.)

The first command deletes the manual rule pointing at `DMZ_WEB`; the second installs the same Section 1 exemption with `destination static PARTNER_APP PARTNER_APP` while leaving the Auto NAT rules in Section 2 untouched.

### What you should see

Wait about 30 seconds before testing.

### Why this matters

Both the source (`DMZ_TO_PARTNER_NO_NAT`, `10.150.30.0/24`) and destination (`PARTNER_APP`, `10.150.40.100/32`) now match the real traffic flow between `DMZ_WEB` and `PARTNER_APP`.

## Prove that it's fixed

Run `show nat detail` and `packet-tracer` again on `ASAV1`.

On ASAV1:

```
show nat detail
packet-tracer input dmz tcp 10.150.30.100 12345 10.150.40.100 8443
```

### What you should see

From `show nat detail`:

```text
Manual NAT Policies (Section 1)
1 (dmz) to (partner) source static DMZ_TO_PARTNER_NO_NAT DMZ_TO_PARTNER_NO_NAT  destination static PARTNER_APP PARTNER_APP no-proxy-arp route-lookup
...
    Destination - Origin: 10.150.40.100/32, Translated: 10.150.40.100/32
```

From `packet-tracer input dmz tcp 10.150.30.100 12345 10.150.40.100 8443`:

```text
Phase: 2
Type: UN-NAT
...
Untranslate 10.150.40.100/8443 to 10.150.40.100/8443
...
Phase: 4
Type: NAT
...
Static translate 10.150.30.100/12345 to 10.150.30.100/12345
```

Rule 1 in `show nat detail` now shows `Destination - Origin: 10.150.40.100/32, Translated: 10.150.40.100/32`, and `packet-tracer` now hits that rule in `Phase: 2` (`UN-NAT`, `Untranslate 10.150.40.100/8443 to 10.150.40.100/8443`), and `Phase: 4` (`Static translate 10.150.30.100/12345 to 10.150.30.100/12345`).

### Why this matters

This lab has no automated traffic check because packets passed before the fix too; `show nat detail` and `packet-tracer` prove the twice-NAT exemption now matches `DMZ_WEB` to `PARTNER_APP` traffic as designed.
