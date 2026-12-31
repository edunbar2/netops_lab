# “Nobody can watch the live video”

## See the RP R3_SOURCE uses

In PIM Sparse Mode, every router must agree on the Rendezvous Point (RP) address. Check which RP `R3_SOURCE` is using, inspect its configured line, and compare with `R2_RECEIVER`.

On R3_SOURCE:

```
show ip pim rp mapping
show running-config | include rp-address
```

On R2_RECEIVER:

```
show ip pim rp mapping
```

### How it works

(What an RP does is explained in the lesson *How multicast reaches many screens*.)

- `show ip pim rp mapping` lists which RP address the router uses for each multicast group range.
- `Group(s): 224.0.0.0/4, Static` means a single statically configured RP is used for all IPv4 multicast groups.
- `(?)` after the IP address simply means the router could not resolve a DNS hostname for that address; it is not an error.

### What you should see

`R3_SOURCE` shows:

```text
PIM Group-to-RP Mappings

Group(s): 224.0.0.0/4, Static
    RP: 10.120.99.99 (?)
```

And its configuration line:

```text
ip pim rp-address 10.120.99.99
```

`R2_RECEIVER` shows:

```text
PIM Group-to-RP Mappings

Group(s): 224.0.0.0/4, Static
    RP: 10.120.1.1 (?)
```

`R3_SOURCE` points to `10.120.99.99`, while `R2_RECEIVER` points to `10.120.1.1`.

### Why this matters

If the source router and receiver router disagree on the RP, they never meet at the same router for PIM Sparse Mode.

## Point R3_SOURCE at the right RP

Remove the wrong static RP line on `R3_SOURCE` and configure `10.120.1.1` to match `R2_RECEIVER`, then wait about 70 seconds.

On R3_SOURCE:

```
configure terminal
no ip pim rp-address 10.120.99.99
ip pim rp-address 10.120.1.1
end
<!-- wait 70 -->
```

### How it works

- `ip pim rp-address <ip>` sets a static RP for multicast groups (`224.0.0.0/4` when no access list is named).
- Removing `10.120.99.99` first keeps only the intended static RP line in the running configuration.

### What you should see

Your timestamp will differ:

```text
*Dec 31 08:40:51.262: %SYS-5-CONFIG_I: Configured from console by console
```

### Why this matters

All routers in the PIM Sparse Mode domain must share the same RP address.

## Prove that it’s fixed

After waiting about 70 seconds, check the RP mapping on `R3_SOURCE` again. (This lab does not send multicast traffic, so this state check confirms the RP mapping matches.)

On R3_SOURCE:

```
show ip pim rp mapping
```

### What you should see

This log message appeared on its own right after the change (your timestamp will differ):

```text
*Dec 31 08:40:51.334: %LINEPROTO-5-UPDOWN: Line protocol on Interface Tunnel0, changed state to up
```

Then `show ip pim rp mapping` shows:

```text
PIM Group-to-RP Mappings

Group(s): 224.0.0.0/4, Static
    RP: 10.120.1.1 (?)
```

`Tunnel0` came up automatically because IOS creates a PIM register tunnel interface toward a reachable RP (`10.120.1.1`). The RP mapping on `R3_SOURCE` now matches `R2_RECEIVER`.

### Why this matters

`R3_SOURCE` now uses the same RP (`10.120.1.1`) as the rest of the topology instead of `10.120.99.99`.
