# “Rogue DHCP checks aren’t catching traffic on VLAN 10”

## See the problem for yourself

Check DHCP snooping status on `ACCESS1` to see which VLANs are protected and which ports are trusted.

On ACCESS1:

```
show ip dhcp snooping
```

### How it works

(`show ip dhcp snooping` and why snooping needs both a global switch and a per-VLAN list are explained in “I plugged in, but I never get an address” and the lesson *How a switch spots false servers*.)

- In the table at the bottom, each port with a trust setting or rate limit appears with `Trusted` (`yes` means DHCP server replies are accepted), `Allow option` (`yes` allows DHCP Option 82 packets on that trusted port), and `Rate limit (pps)` (`unlimited` means no packet rate limit).

### What you should see

The key lines (leaving out the `L3 Interfaces`, `option 82`, `hwaddr`, and `giaddr` lines):

```text
Switch DHCP snooping is enabled
Switch DHCP gleaning is disabled
DHCP snooping is configured on following VLANs:
20
DHCP snooping is operational on following VLANs:
20
Interface                  Trusted    Allow option    Rate limit (pps)
-----------------------    -------    ------------    ----------------
GigabitEthernet0/0         yes        yes             unlimited
  Custom circuit-ids:
GigabitEthernet0/1         yes        yes             unlimited
  Custom circuit-ids:
```

DHCP snooping is enabled globally, and both uplinks (`GigabitEthernet0/0` and `GigabitEthernet0/1`) are trusted (`yes`). However, it is configured and operational only on VLAN `20`. VLAN `10` (the users’ VLAN) is missing.

### Why this matters

Turning DHCP snooping on globally protects nothing by itself—only the VLANs listed under `configured on following VLANs` and `operational on following VLANs` are checked. Right now VLAN `10` has no rogue-DHCP protection.

## Find where the fault is

Look at every `snooping` line in `ACCESS1`’s running configuration.

On ACCESS1:

```
show running-config | include snooping
```

### What you should see

```text
ip dhcp snooping vlan 20
ip dhcp snooping
 ip dhcp snooping trust
 ip dhcp snooping trust
```

(`| include` is explained in “Which router is this switch connected to?”.)

The two indented `ip dhcp snooping trust` lines sit under interface sections (the `interface` headers are hidden by `| include`). At the global level, `ip dhcp snooping` is enabled, but the VLAN line lists only `20` instead of `10,20`.

### Why this matters

Checking the running configuration confirms the exact line to replace, and shows that you do not need to change either uplink’s trust setting.

## Make the fix

Remove the VLAN `20`-only line and configure DHCP snooping for both VLAN `10` and VLAN `20`. After `end`, wait about 60 seconds before you check.

On ACCESS1:

```
configure terminal
no ip dhcp snooping vlan 20
ip dhcp snooping vlan 10,20
end
<!-- wait 60 -->
```

### How it works

- `no ip dhcp snooping vlan 20` clears the old single-VLAN line.
- `ip dhcp snooping vlan 10,20` enables DHCP snooping on both VLAN `10` and VLAN `20` in one list.

### What you should see

The prompt returns to `ACCESS1#`. The `%SYS-5-CONFIG_I` message may appear afterward to note that the configuration changed.

### Why this matters

Listing both VLANs protects users on VLAN `10` without turning off protection on VLAN `20` (phones).

## Prove that it's fixed

Run `show ip dhcp snooping` on `ACCESS1` again.

On ACCESS1:

```
show ip dhcp snooping
```

### What you should see

The key lines (leaving out the `L3 Interfaces`, `option 82`, `hwaddr`, and `giaddr` lines):

```text
Switch DHCP snooping is enabled
Switch DHCP gleaning is disabled
DHCP snooping is configured on following VLANs:
10,20
DHCP snooping is operational on following VLANs:
10,20
Interface                  Trusted    Allow option    Rate limit (pps)
-----------------------    -------    ------------    ----------------
GigabitEthernet0/0         yes        yes             unlimited
  Custom circuit-ids:
GigabitEthernet0/1         yes        yes             unlimited
  Custom circuit-ids:
```

Both `configured on following VLANs` and `operational on following VLANs` now show `10,20`, and both uplinks remain trusted.

### Why this matters

Checking `operational`—not just the configuration line—proves DHCP snooping is actively protecting both VLAN `10` and VLAN `20`.
