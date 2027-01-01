# “My PC on VLAN 10 can’t get a DHCP lease”

## See the problem for yourself

Start with a quick ping from `DIST1` to `DIST2` (`10.130.0.2`) on the direct link between the distribution routers.

On DIST1:

```
ping 10.130.0.2
```

### What you should see

```text
Sending 5, 100-byte ICMP Echos to 10.130.0.2, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/1/2 ms
```

All five replies come back (`100 percent (5/5)`). That ping only tests the direct link between `DIST1` and `DIST2`, not DHCP traffic through `ACCESS1`. Next, check DHCP snooping on `ACCESS1` itself.

### Why this matters

Confirming the direct link between the distribution routers is healthy lets you focus right away on `ACCESS1`, where DHCP replies enter the access layer.

## Find where the fault is

Check DHCP snooping status and the trusted-port table on `ACCESS1`. `Gi0/0` connects to `DIST1`, and `Gi0/1` connects to `DIST2`.

On ACCESS1:

```
show ip dhcp snooping
```

### How it works

(`show ip dhcp snooping` and `ip dhcp snooping trust` are explained in “I plugged in, but I never get an address”, and reading the populated trust-table columns is covered in “Rogue DHCP checks aren’t catching traffic on VLAN 10”.)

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
GigabitEthernet0/1         yes        yes             unlimited
  Custom circuit-ids:
```

DHCP snooping is enabled and operational on VLANs `10,20`, so the VLAN list is fine. However, the table at the bottom only lists ports that have a trust setting or a rate limit: `GigabitEthernet0/1` (to `DIST2`) is trusted, while `GigabitEthernet0/0` (to `DIST1`) is missing.

### Why this matters

Because `Gi0/0` is absent from the trusted-port table, `ACCESS1` treats it as untrusted and drops legitimate DHCP replies arriving from `DIST1` (which relays requests to `DHCP_SERVER`).

## Make the fix

Trust `Gi0/0` (the uplink to `DIST1`) for DHCP snooping. Do not trust user-facing ports. After `end`, wait about 60 seconds before you check.

On ACCESS1:

```
configure terminal
interface Gi0/0
ip dhcp snooping trust
end
<!-- wait 60 -->
```

### What you should see

The prompt returns to `ACCESS1#`. The `%SYS-5-CONFIG_I` message may appear afterward to note that the configuration changed.

### Why this matters

Trusting `Gi0/0` restores DHCP replies from `DIST1` while leaving all access ports untrusted so rogue DHCP servers are still blocked.

## Prove that it's fixed

Run `show ip dhcp snooping` on `ACCESS1` again to confirm both uplinks appear as trusted.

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

Both `GigabitEthernet0/0` and `GigabitEthernet0/1` now show `Trusted: yes`, `Allow option: yes`, and `Rate limit (pps): unlimited`, while DHCP snooping remains enabled and operational on VLANs `10,20`.

### Why this matters

Both uplinks are now trusted, and no access ports were added to the trusted list.
