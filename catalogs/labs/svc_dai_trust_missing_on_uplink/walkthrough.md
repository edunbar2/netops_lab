# “Valid ARP traffic from upstream keeps getting dropped”

## See the problem for yourself

Start with a quick check on the direct link between `DIST1` and `DIST2` (`10.130.0.2`).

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

All five replies come back (`100 percent (5/5)`). Notice that `10.130.0.2` is `DIST2` on the direct link between the two distribution routers, so this ping does not pass through `ACCESS1`. It only confirms that the two distribution routers can reach each other; the ARP inspection fault lives on `ACCESS1`, which you will inspect next.

### Why this matters

Checking the direct link first tells you the upstream routers themselves are reachable, so you know to look on `ACCESS1` next.

## Find where the fault is

Check which ports on `ACCESS1` are trusted for Dynamic ARP Inspection (DAI). `Gi0/0` is the uplink to `DIST1`, and `Gi0/1` is the uplink to `DIST2`.

On ACCESS1:

```
show ip arp inspection interfaces
```

### How it works

(ARP, Dynamic ARP Inspection, and `ip arp inspection trust` are explained in “Nothing works since the security change” and the lesson *How a switch spots false servers*.)

- `show ip arp inspection interfaces` lists every switch port with three columns:
  - `Trust State`: `Trusted` ports pass ARP traffic without checking the DHCP snooping binding table; `Untrusted` ports check every incoming ARP packet.
  - `Rate (pps)`: the limit on ARP packets per second (`None` on a trusted port, `15` by default on an untrusted port).
  - `Burst Interval`: how many seconds the rate limit is measured over (`N/A` on a trusted port, `1` by default on an untrusted port).
- `%SW_DAI-4-DHCP_SNOOPING_DENY` logs each ARP packet dropped on an untrusted port, showing the port, VLAN, sender MAC/IP, and target MAC/IP inside brackets.

### What you should see

The table has 16 ports; here are the header and first three rows (`Gi0/3` through `Gi3/3` are all `Untrusted`, `15`, `1`), along with the DAI log message:

```text
 Interface        Trust State     Rate (pps)    Burst Interval
 ---------------  -----------     ----------    --------------
 Gi0/0            Untrusted               15                 1
 Gi0/1            Trusted               None               N/A
 Gi0/2            Untrusted               15                 1
```

```text
*Dec 31 18:25:59.788: %SW_DAI-4-DHCP_SNOOPING_DENY: 1 Invalid ARPs (Res) on Gi0/0, vlan 20.([0000.0c07.ac14/10.130.20.1/aabb.cc00.0e00/10.130.20.100/18:25:58 UTC Thu Dec 31 2026])
```

(The timestamp and target MAC address in your log line may differ.)

`Gi0/1` (to `DIST2`) is `Trusted`, but `Gi0/0` (to `DIST1`) is `Untrusted`. In the log message, `ACCESS1` dropped an ARP response (`Res`) arriving on `Gi0/0` in VLAN `20` from `10.130.20.1` (`0000.0c07.ac14`, the HSRP virtual address on `DIST1`).

### Why this matters

`ACCESS1` never learns DHCP snooping bindings for upstream routers behind an uplink. Because `Gi0/0` is untrusted, DAI drops legitimate ARP replies coming from `DIST1`.

## Make the fix

Mark `Gi0/0` (the uplink to `DIST1`) as trusted for DAI. Leave every user-facing port untrusted. After `end`, wait about 60 seconds before you check.

On ACCESS1:

```
configure terminal
interface Gi0/0
ip arp inspection trust
end
<!-- wait 60 -->
```

### What you should see

The prompt returns to `ACCESS1#`. The `%SYS-5-CONFIG_I` message may appear afterward to note that the configuration changed.

### Why this matters

Trusting only the known uplinks (`Gi0/0` and `Gi0/1`) lets upstream ARP traffic pass while user ports remain protected by DAI.

## Prove that it's fixed

Check `show ip arp inspection interfaces` on `ACCESS1` and confirm the direct link between `DIST1` and `DIST2` still responds.

On ACCESS1:

```
show ip arp inspection interfaces
```

On DIST1:

```
ping 10.130.0.2
```

### What you should see

From `ACCESS1` (showing the header and first three rows; `Gi0/3` through `Gi3/3` remain `Untrusted`, `15`, `1`):

```text
 Interface        Trust State     Rate (pps)    Burst Interval
 ---------------  -----------     ----------    --------------
 Gi0/0            Trusted               None               N/A
 Gi0/1            Trusted               None               N/A
 Gi0/2            Untrusted               15                 1
```

From `DIST1`:

```text
Sending 5, 100-byte ICMP Echos to 10.130.0.2, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 1/1/2 ms
```

Both uplinks (`Gi0/0` and `Gi0/1`) now show `Trusted` with `None` / `N/A`, while `Gi0/2` and every other port stay `Untrusted`. Notice that `DIST1`’s ping to `10.130.0.2` already passed before the fix; the proof that DAI is fixed is `Gi0/0` moving from `Untrusted` to `Trusted` while access ports stay untrusted.

### Why this matters

Verifying the full interface table proves you trusted only the missing uplink and left the rest of the switch protected.
