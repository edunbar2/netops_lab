# “Our two switches don’t back each other up”

## See the problem for yourself

Check whether the vPC feature is turned on on `NX1`, and try viewing its vPC status.

On NX1:

```
show feature | include vpc
<!-- refused -->
show vpc brief
```

### How it works

- **vPC** (Virtual Port Channel) lets two Cisco Nexus switches work together as a redundant pair. They exchange control and traffic over a **peer-link** and check whether the other switch is alive over a **peer-keepalive** link.
- On NX-OS, optional software features start turned off. `show feature | include vpc` shows the feature name, instance (`1`), and state (`enabled` or `disabled`).
- `show vpc brief` summarizes a Nexus switch’s vPC domain, peer adjacency, keepalive status, consistency checks, role, and peer-link.

### What you should see

```text
vpc                    1          disabled
```

And from `show vpc brief`:

```text
NX1#show vpc brief
              ^
% Invalid command at '^' marker.
```

`vpc` is `disabled`, so `NX1` does not even recognize `show vpc brief` yet.

### Why this matters

On NX-OS, a disabled feature hides all of its commands. Until `feature vpc` is enabled, `NX1` cannot participate in the pair with `NX2`.

## Find what NX1 is missing

Try viewing the vPC section of `NX1`’s running configuration.

On NX1:

```
<!-- refused -->
show running-config vpc
```

### How it works

- `show running-config vpc` shows only the vPC settings stored in the running configuration on NX-OS.

### What you should see

```text
NX1#show running-config vpc
                          ^
% Invalid command at '^' marker.
```

Because `feature vpc` is off, `NX1` rejects `show running-config vpc` too—it could not accept or keep any vPC domain or peer-link commands while the feature was disabled.

### Why this matters

Turning on `feature vpc` alone is not enough. You also have to enter the vPC domain, its peer-keepalive link, and the peer-link assignment on `port-channel10`.

## Enable vPC on NX1

Turn on `feature vpc`, configure `vpc domain 10` with its peer-keepalive addresses pointing to `NX2` (`10.200.0.2`), and assign `port-channel10` as the `vpc peer-link`. After `end`, wait about 60 seconds for the two switches to form their vPC adjacency.

On NX1:

```
configure terminal
feature vpc
vpc domain 10
peer-keepalive destination 10.200.0.2 source 10.200.0.1 vrf default
exit
interface port-channel10
vpc peer-link
end
<!-- wait 60 -->
```

### How it works

- `feature vpc` turns on vPC so the switch accepts vPC commands.
- `vpc domain 10` creates domain `10` (matching `NX2`) and enters `NX1(config-vpc-domain)#`.
- `peer-keepalive destination 10.200.0.2 source 10.200.0.1 vrf default` tells `NX1` to send heartbeat messages from `10.200.0.1` to `NX2`’s `10.200.0.2` in the default VRF.
- `vpc peer-link` under `interface port-channel10` marks `port-channel10` as the link between the two peers. NX-OS automatically switches that port-channel to spanning tree `network` port type to enable Bridge Assurance.

### What you should see

Entering `vpc domain 10` takes about 9 seconds. Two STP warnings (`%STP-2`) appear—one noting that `vPC peer-switch configuration is disabled` (`%STP-2-VPC_PEERSWITCH_CONFIG_DISABLED`), and another when you enter `vpc peer-link` noting that Bridge Assurance must be enabled at the remote end and that the port type changed to `network` (`%STP-2-BRIDGE_ASSURANCE_WARNING`). Both are normal here. Wait about 60 seconds after `end` before verifying.

### Why this matters

`NX1` now has the vPC feature, domain, keepalive, and peer-link configured to match `NX2`.

## Prove that it’s fixed

Confirm that `vpc` is enabled on `NX1`, and check `show vpc brief` on both `NX1` and `NX2`.

On NX1:

```
show feature | include vpc
show vpc brief
```

On NX2:

```
show vpc brief
```

### What you should see

From `NX1`’s `show feature | include vpc`:

```text
vpc                    1          enabled 
```

From `NX1`’s `show vpc brief` (selected status lines and peer-link table):

```text
vPC domain id                     : 10  
Peer status                       : peer adjacency formed ok      
vPC keep-alive status             : peer is alive                 
Configuration consistency status  : success 
Per-vlan consistency status       : success                       
Type-2 consistency status         : success 
vPC role                          : secondary                     

vPC Peer-link status
---------------------------------------------------------------------
id    Port   Status Active vlans    
--    ----   ------ -------------------------------------------------
1     Po10   up     10,20
```

From `NX2`’s `show vpc brief` (same fields):

```text
vPC domain id                     : 10  
Peer status                       : peer adjacency formed ok      
vPC keep-alive status             : peer is alive                 
Configuration consistency status  : success 
Per-vlan consistency status       : success                       
Type-2 consistency status         : success 
vPC role                          : primary                       

vPC Peer-link status
---------------------------------------------------------------------
id    Port   Status Active vlans    
--    ----   ------ -------------------------------------------------
1     Po10   up     10,20
```

Both switches show `peer adjacency formed ok`, `peer is alive`, and `success` on all three consistency checks. One switch holds the `primary` role and the other is `secondary` (which is which can differ from run to run), and `Po10` is `up` carrying VLANs `10,20`.

### Why this matters

Checking both switches confirms `NX1` and `NX2` agree on domain `10`, keepalive, consistency, and peer-link VLANs—they are working as a redundant pair again.
