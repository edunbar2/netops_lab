# Lock down the empty desks

## Find the port that nothing uses

List SW1’s ports to find one that is unused but still turned on, then read its configuration.

On SW1:

```
show interfaces status
show running-config interface Ethernet0/3
```

### How it works

(`show interfaces status` is explained in “My PC is plugged in, but nothing loads”, and `show running-config interface` in “Since I moved desks, nothing works”.)

An **unused port** left turned on in an active VLAN is an easy way into the network. Anyone who walks up to an empty desk’s wall jack can plug in a laptop or rogue device and immediately join VLAN `10` without permission.

### What you should see

From `show interfaces status`, leaving out the `Type` column and the unnamed ports (`Et1/0` through `Et7/3`):

```text
Port   Name   Status     Vlan Duplex Speed
Et0/0  to R1  connected  10     full  auto
Et0/1  PC1    connected  10     full  auto
Et0/2  PC2    connected  10     full  auto
Et0/3  unused connected  10     full  auto
```

`Et0/3` is labeled `unused`, yet its `Status` is `connected` and it sits in VLAN `10` (remember this virtual switch shows `connected` for any port that is turned on).

From `show running-config interface Ethernet0/3`, leaving out the header lines, `!`, and `end`:

```text
interface Ethernet0/3
 description unused
 switchport access vlan 10
 switchport mode access
```

There is no `shutdown` line on `Ethernet0/3`.

### Why this matters

Leaving `Ethernet0/3` enabled in VLAN `10` exposes the user network on a jack that no device needs.

## Turn it off

Shut down `Ethernet0/3` on SW1.

On SW1:

```
configure terminal
interface Ethernet0/3
shutdown
end
```

### How it works

(`shutdown` is explained in “My PC takes ages to get online after I plug in”.) Here, instead of turning it right back on, you leave it off so the port stays disabled until someone really needs it.

### What you should see

The prompt moves into interface configuration mode and back to `SW1#`:

```text
SW1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
SW1(config)#interface Ethernet0/3
SW1(config-if)#shutdown
SW1(config-if)#end
```

### Why this matters

Shutting down only `Ethernet0/3` closes the unused jack without affecting R1, PC1, or PC2.

## Prove that it's fixed

Check `show interfaces status` and the running settings for `Ethernet0/3` again.

On SW1:

```
show interfaces status
show running-config interface Ethernet0/3
```

### What you should see

From `show interfaces status`, leaving out the `Type` column and `Et1/0` through `Et7/3`:

```text
Port   Name   Status     Vlan Duplex Speed
Et0/0  to R1  connected  10     full  auto
Et0/1  PC1    connected  10     full  auto
Et0/2  PC2    connected  10     full  auto
Et0/3  unused disabled   10     full  auto
```

`Et0/3` now says `disabled`, while `Et0/0`, `Et0/1`, and `Et0/2` stay `connected`.

From `show running-config interface Ethernet0/3`, leaving out the header lines, `!`, and `end`:

```text
interface Ethernet0/3
 description unused
 switchport access vlan 10
 switchport mode access
 shutdown
```

Two log messages also appeared around those commands (your timestamps will differ):

```text
*Dec 29 01:27:54.490: %SYS-5-CONFIG_I: Configured from console by console
*Dec 29 01:27:55.587: %LINK-5-CHANGED: Interface Ethernet0/3, changed state to administratively down
```

### Why this matters

Confirming `disabled` in `show interfaces status` and `shutdown` in the interface settings proves the unused port is turned off while the active ports keep working.
