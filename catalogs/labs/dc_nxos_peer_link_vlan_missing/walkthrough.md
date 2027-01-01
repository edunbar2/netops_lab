# “The application server can’t reach the database”

## See the problem for yourself

List the VLANs on `NX1`, and check which VLANs `NX2` allows across its trunks.

On NX1:

```
show vlan brief
```

On NX2:

```
show interface trunk
```

### How it works

(`show vlan brief` is explained in “Since I moved desks, nothing works”, and `show interfaces trunk` in “I can’t reach the management tools”.)

- On NX-OS, `show vlan brief` lists port-channels (like `Po10`) alongside physical Ethernet ports.
- On NX-OS, the trunk command uses singular `interface`: `show interface trunk`.
- Its first table shows `trnk-bndl` for a physical port bundled inside a port-channel (`Eth1/1` in `Po10`). Later tables list `Vlans Allowed on Trunk`, `Vlans Err-disabled on Trunk`, `STP Forwarding`, and `Vlans in spanning tree forwarding state and not pruned` (where `Feature VTP is not enabled` is normal when VTP is off).

### What you should see

From `NX1`’s `show vlan brief` (lines listing VLAN `1` ports `Eth1/4` through `Eth1/64` omitted):

```text
VLAN Name                             Status    Ports
---- -------------------------------- --------- -------------------------------
10   APP                              active    Po10, Eth1/1, Eth1/3
20   DB                               active    Po10, Eth1/1
```

From `NX2`’s `show interface trunk`:

```text
--------------------------------------------------------------------------------
Port          Native  Status        Port
              Vlan                  Channel
--------------------------------------------------------------------------------
Eth1/1        1       trnk-bndl     Po10
Po10          1       trunking      --

--------------------------------------------------------------------------------
Port          Vlans Allowed on Trunk
--------------------------------------------------------------------------------
Eth1/1        10
Po10          10

--------------------------------------------------------------------------------
Port          Vlans Err-disabled on Trunk
--------------------------------------------------------------------------------
Eth1/1        none
Po10          none

--------------------------------------------------------------------------------
Port          STP Forwarding
--------------------------------------------------------------------------------
Eth1/1        none
Po10          10

--------------------------------------------------------------------------------
Port          Vlans in spanning tree forwarding state and not pruned
--------------------------------------------------------------------------------
Eth1/1        Feature VTP is not enabled
none
Po10          Feature VTP is not enabled
10
```

`NX1` has both VLAN `10` (`APP`) and VLAN `20` (`DB`) on `Po10`, but `NX2` only allows and forwards VLAN `10` on `Po10` and `Eth1/1`.

### Why this matters

Without VLAN `20` allowed on `NX2`’s end of the peer-link, database traffic cannot cross between the two switches.

## Find the peer link

Inspect `port-channel10`’s running configuration on `NX2`.

On NX2:

```
show running-config interface port-channel10
```

### What you should see

The `!Command:`, `!Running configuration last done at:`, `!Time:`, and `version` header lines are omitted:

```text
interface port-channel10
  switchport mode trunk
  switchport trunk allowed vlan 10
  spanning-tree port type network
  vpc peer-link
```

`switchport trunk allowed vlan 10` restricts the peer-link to VLAN `10` only.

### Why this matters

The allowed-VLAN list belongs on the port-channel interface (`port-channel10`) so both the port-channel and its member port stay in sync.

## Allow VLAN 20 over the peer link

Update the allowed-VLAN list on `port-channel10` on `NX2` to include both VLAN `10` and VLAN `20`. After `end`, wait about 40 seconds for spanning tree and vPC to settle.

On NX2:

```
configure terminal
interface port-channel10
switchport trunk allowed vlan 10,20
end
<!-- wait 40 -->
```

### How it works

(Keeping existing VLANs when replacing `switchport trunk allowed vlan` is explained in “PC2’s traffic can’t use one of the two paths”.)

- Configuring `switchport trunk allowed vlan 10,20` on `port-channel10` updates both `Po10` and its member port `Eth1/1` together.

### What you should see

The prompt returns to `NX2#`. Wait about 40 seconds before verifying.

### Why this matters

Both switches now allow VLAN `10` and VLAN `20` across the peer-link.

## Prove that it’s fixed

Check `show vlan brief` on `NX1`, and check `show interface trunk` and `show vpc brief` on `NX2`.

On NX1:

```
show vlan brief
```

On NX2:

```
show interface trunk
show vpc brief
```

### What you should see

From `NX1`’s `show vlan brief` (VLAN `1` lines omitted):

```text
VLAN Name                             Status    Ports
---- -------------------------------- --------- -------------------------------
10   APP                              active    Po10, Eth1/1, Eth1/3
20   DB                               active    Po10, Eth1/1
```

From `NX2`’s `show interface trunk`:

```text
--------------------------------------------------------------------------------
Port          Native  Status        Port
              Vlan                  Channel
--------------------------------------------------------------------------------
Eth1/1        1       trnk-bndl     Po10
Po10          1       trunking      --

--------------------------------------------------------------------------------
Port          Vlans Allowed on Trunk
--------------------------------------------------------------------------------
Eth1/1        10,20
Po10          10,20

--------------------------------------------------------------------------------
Port          Vlans Err-disabled on Trunk
--------------------------------------------------------------------------------
Eth1/1        none
Po10          none

--------------------------------------------------------------------------------
Port          STP Forwarding
--------------------------------------------------------------------------------
Eth1/1        none
Po10          10,20

--------------------------------------------------------------------------------
Port          Vlans in spanning tree forwarding state and not pruned
--------------------------------------------------------------------------------
Eth1/1        Feature VTP is not enabled
none
Po10          Feature VTP is not enabled
10,20
```

From `NX2`’s `show vpc brief` (selected status lines and peer-link table):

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

`NX2` now allows `10,20` on both `Eth1/1` and `Po10`, forwards both VLANs on `Po10`, and reports `Active vlans` `10,20` on the vPC peer-link with `success` on all consistency checks.

### Why this matters

Both ends of the peer-link now carry VLAN `10` and VLAN `20`, allowing the application and database VLANs to communicate across the Nexus pair.
