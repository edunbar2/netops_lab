# “Nobody on this floor can reach other departments”

## See the problem for yourself

The two PCs belong to different departments, so test whether USER_PC can communicate with MGMT_PC. When pings receive no answer, they take a few seconds to time out, so wait for the prompt to return before continuing.

On USER_PC:

```
ping -c 4 192.168.99.100
```

### What you should see

100% packet loss. None of the four pings received a reply.

### Why this matters

You now have a test that fails. Once this same ping succeeds, you know the problem is resolved.

## Find out how far each PC gets

The two PCs sit in different VLANs. Because a VLAN creates an isolated network inside the switch, devices in different VLANs cannot communicate directly, even when plugged into the same switch.

To reach another network, each PC first forwards its traffic to its default gateway. Router R1 serves as that gateway, holding an IP address in each VLAN. Check whether either PC can reach R1.

On USER_PC:

```
ping -c 4 192.168.10.1
```

On MGMT_PC:

```
ping -c 4 192.168.99.1
```

### What you should see

100% packet loss on both PCs. Neither PC can reach its own gateway.

### Why this matters

Two independent PCs rarely fail at the exact same moment. When multiple users experience an outage together, look for shared infrastructure along their path. Here, both PCs rely on switch SW1, router R1, and the physical link between them.

## Look at the ports on the switch

List the first four ports on SW1 to check how they are configured. Piping through include filters out unneeded ports, but be careful not to put spaces around the second “|”. Look at the Name column to verify which port connects where.

On SW1:

```
show interfaces status | include Port|Et0/
```

### What you should see

USER_PC is on Et0/1, short for Ethernet0/1, in VLAN 10, while MGMT_PC is on Et0/2 in VLAN 99. Both access port assignments are correct.

Now check Et0/0, the uplink port connecting to R1. Its Vlan column shows 10. For a link that carries traffic for multiple VLANs, this column should show “trunk”.

### Why this matters

An access port belongs to a single VLAN and connects an end device such as a PC. A trunk carries multiple VLANs across a single physical cable. The uplink to R1 must be configured as a trunk because R1 acts as the default gateway for every VLAN.

## Make sure that there is no trunk

Query the switch for its active trunk interfaces.

On SW1:

```
show interfaces trunk
```

### What you should see

Nothing is displayed. The prompt returns immediately because SW1 has no active trunk ports.

### Why this matters

This confirms the clue from the interface status table. An empty result is still definitive diagnostic information.

## Check what the router expects

Before changing SW1, inspect how the other end of the link is configured on R1.

On R1:

```
show ip interface brief | include Interface|Ethernet0/0
```

### What you should see

Ethernet0/0 appears four times: once as the physical interface, and three times as subinterfaces ending in .10, .20, and .99. Each of the three subinterfaces hosts the default gateway for its respective VLAN.

### Why this matters

These logical divisions of a physical port are called subinterfaces. R1 dedicates one subinterface per VLAN and identifies incoming traffic by reading its 802.1Q tag, a VLAN header added to the frame. Only trunk ports add these tags.

Now the cause of the failure is clear. SW1’s uplink port operates as an access port in VLAN 10. USER_PC’s traffic reaches R1 without an 802.1Q tag, so R1 cannot map it to a subinterface and drops it. Meanwhile, MGMT_PC traffic belongs to VLAN 99, so SW1 never transmits it out an access port in VLAN 10 at all.

## Turn the port into a trunk

Select the uplink interface connecting to R1 and configure it as a trunk. The first switchport command selects standard 802.1Q framing (dot1q). The second sets the port to trunk mode. The third restricts allowed VLANs to those needed by the lab. Type the VLAN list without spaces.

On SW1:

```
configure terminal
interface Ethernet0/0
switchport trunk encapsulation dot1q
switchport mode trunk
switchport trunk allowed vlan 10,20,99
end
```

### What you should see

The prompt changes to SW1(config-if)# while configuring the port, then returns to SW1#. Any console message beginning with % simply notes that the port transitioned state or was reconfigured, and can be ignored.

### Why this matters

Command order is critical on this switch platform. Cisco IOS will reject the switchport mode trunk command until you define the encapsulation protocol with switchport trunk encapsulation dot1q.

## Check the new trunk

The switch port briefly transitions down while its operating mode changes. Wait about 10 seconds, then display the trunk table again. If the list is still empty, wait a moment and rerun the command.

On SW1:

```
show interfaces trunk
```

### What you should see

The command returns several summary blocks. In the first block, Et0/0 displays a status of “trunking”. In the “Vlans allowed on trunk” block, it lists 10,20,99.

### Why this matters

Verify your configuration directly on the switch before testing from the PCs. If pings still fail, you know the trunk link is up and you can focus your investigation elsewhere.

## Prove that it’s fixed

Wait about 40 seconds before testing, allowing Spanning Tree to transition the newly converted trunk through listening and learning into forwarding state. Then repeat your original ping check.

On USER_PC:

```
ping -c 4 192.168.99.100
```

### What you should see

Replies from 192.168.99.100. The first ping may drop while ARP resolves the addresses along the path. If all four drop, wait a few more seconds and retry.

### Why this matters

This test traverses both VLANs, the newly formed trunk, and router R1, confirming the complete end-to-end path is operational.
