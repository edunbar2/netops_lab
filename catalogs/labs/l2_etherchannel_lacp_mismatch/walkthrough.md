# “The extra link between the two access switches does nothing”

## See the problem

Start by checking the state of the port-channel on `ACC1`.

On ACC1:

```
show etherchannel summary
```

### How it works

(EtherChannel, LACP, `show etherchannel summary`, and `(P)` are explained in the lesson *How several links act as one* and in “We added a second link, and now nothing gets across”.)

- `SD` next to `Po12` means Layer 2 (`S`) and down (`D`).
- `SU` means Layer 2 (`S`) and in use (`U`).
- `(s)` next to a member port means suspended—it is not forwarding in the bundle.

### What you should see

We omitted the flag legend lines above the table.

```text
Number of channel-groups in use: 1
Number of aggregators:           1

Group  Port-channel  Protocol    Ports
------+-------------+-----------+-----------------------------------------------
12     Po12(SD)        LACP        Et0/1(s)
```

`Po12` is Layer 2 down (`SD`), and `Et0/1` is suspended (`s`) instead of bundled (`P`).

### Why this matters

You can see that the bundle between `ACC1` and `ACC2` has not formed.

## Check the mode on the ACC2 port

Look at how `ACC2` configures its end of the link to `ACC1`.

On ACC2:

```
show running-config interface Ethernet0/1
```

### What you should see

```text
interface Ethernet0/1
 description to ACC1
 switchport trunk encapsulation dot1q
 switchport trunk native vlan 100
 switchport trunk allowed vlan 10,20,100
 switchport mode trunk
 channel-group 12 mode on
end
```

`ACC2` uses `channel-group 12 mode on`.

### Why this matters

`mode on` forces the port into a static bundle without sending or answering LACP messages.

## Check the mode on the other end

Check the matching port on `ACC1`.

On ACC1:

```
show running-config interface Ethernet0/1
```

### What you should see

```text
interface Ethernet0/1
 description to ACC2
 switchport trunk encapsulation dot1q
 switchport trunk native vlan 100
 switchport trunk allowed vlan 10,20,100
 switchport mode trunk
 channel-group 12 mode active
end
```

`ACC1` uses `channel-group 12 mode active`.

### Why this matters

`ACC1` waits to negotiate LACP, while `ACC2` is fixed to `mode on` and never speaks LACP. That mismatch keeps `Et0/1` suspended on `ACC1`.

## Use LACP on the ACC2 port too

Remove the static `channel-group 12` setting on `ACC2`, then add it back with LACP `mode active`.

On ACC2:

```
configure terminal
interface Ethernet0/1
no channel-group 12
channel-group 12 mode active
end
<!-- wait 60 -->
```

### How it works

- `no channel-group 12` removes the static `mode on` assignment first so you can re-add the port using LACP `mode active`.

After returning to `ACC2#`, wait about 60 seconds for LACP to negotiate.

### What you should see

The prompt returns to `ACC2#`. As the port changes mode, `Port-channel12` briefly logs going down and coming back up.

### Why this matters

Both switches now actively negotiate LACP on channel-group `12`.

## Prove that it’s fixed

Check `show etherchannel summary` on both switches.

On ACC1:

```
show etherchannel summary
```

On ACC2:

```
show etherchannel summary
```

### What you should see

These messages appeared by themselves on `ACC1`:

```text
*Dec 31 06:25:38.228: %LINEPROTO-5-UPDOWN: Line protocol on Interface Ethernet0/1, changed state to up
*Dec 31 06:25:41.147: %LINK-3-UPDOWN: Interface Port-channel12, changed state to up
*Dec 31 06:25:42.147: %LINEPROTO-5-UPDOWN: Line protocol on Interface Port-channel12, changed state to up
```

And on `ACC1` (flag legend omitted):

```text
Number of channel-groups in use: 1
Number of aggregators:           1

Group  Port-channel  Protocol    Ports
------+-------------+-----------+-----------------------------------------------
12     Po12(SU)        LACP        Et0/1(P)
```

These messages appeared by themselves on `ACC2`:

```text
*Dec 31 06:25:38.146: %SYS-5-CONFIG_I: Configured from console by console
*Dec 31 06:25:38.310: %LINK-3-UPDOWN: Interface Port-channel12, changed state to down
*Dec 31 06:25:41.145: %LINK-3-UPDOWN: Interface Port-channel12, changed state to up
```

And on `ACC2` (flag legend omitted):

```text
Number of channel-groups in use: 1
Number of aggregators:           1

Group  Port-channel  Protocol    Ports
------+-------------+-----------+-----------------------------------------------
12     Po12(SU)        LACP        Et0/1(P)
```

Both switches now show `Po12(SU)` using `LACP` with `Et0/1(P)` bundled.

### Why this matters

Confirming `(SU)` and `(P)` on both ends proves the two switches negotiated the bundle and brought the port-channel into use.
