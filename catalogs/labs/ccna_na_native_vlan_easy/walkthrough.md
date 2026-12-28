# “Our management PCs dropped off after last night’s change”

## See the problem for yourself

Start by pinging the gateway from MGMT_PC, which is the router IP it uses to reach outside networks. When pings receive no answer, they take a few seconds to time out, so wait for the prompt to return before continuing.

On MGMT_PC:

```
ping -c 4 192.168.99.1
```

### What you should see

100% packet loss. None of the four pings received a reply.

### Why this matters

Always reproduce the failure before changing anything. When you run this check again later, it will prove that your fix worked.

## Test a PC that works

MGMT_PC is in VLAN 99 while USER_PC is in VLAN 10. A VLAN creates an isolated network inside the switch, so devices in different VLANs cannot communicate directly, even when plugged into the same switch.

USER_PC uses the same switch, the same cable to the router, and the same router.

On USER_PC:

```
ping -c 4 192.168.10.1
```

### What you should see

Four replies and 0% packet loss. Every packet made it through.

### Why this matters

A working PC rules out multiple potential points of failure. The switch hardware, the router, and the physical cable between them are all operating normally. Focus your investigation on what sets MGMT_PC apart from USER_PC: its specific switch port, or how VLAN 99 is transported across the trunk.

## Check the ports on the switch

List the first four ports on SW1 to check how they are configured. Piping through include filters out unneeded ports, but be careful not to put spaces around the second “|”. Look at the Name column to verify which port connects where.

On SW1:

```
show interfaces status | include Port|Et0/
```

### What you should see

MGMT_PC connects to Et0/2, short for Ethernet0/2, in VLAN 99, which is correct. Et0/0 connects to R1 and shows a status of “trunk”.

### Why this matters

A trunk is a link that carries multiple VLANs over a single cable. MGMT_PC’s access port is configured correctly, so the next logical hop is the trunk link. Although the trunk clearly carries VLAN 10 traffic, trunk configurations can handle specific VLANs differently.

## Look at the trunk

Inspect the trunk configuration on SW1.

On SW1:

```
show interfaces trunk
```

### What you should see

In the first section of output, Et0/0 is trunking with a “Native vlan” of 99. The default native VLAN is usually 1.

### Why this matters

On an 802.1Q trunk, switches add an encapsulation header called a tag to identify which VLAN each frame belongs to. The receiving switch or router reads this tag to place traffic into the right network. The native VLAN is the single exception: frames on the native VLAN cross the trunk without an 802.1Q tag. In this configuration, SW1 treats VLAN 99 as native.

## See what the router expects

R1 divides its physical Ethernet port into logical subinterfaces for each VLAN. The subinterface handling VLAN 99 is named Ethernet0/0.99. Check how it is configured.

On R1:

```
show running-config interface Ethernet0/0.99
```

### What you should see

Notice the command “encapsulation dot1Q 99”. This tells R1 that the subinterface expects frames carrying an 802.1Q tag for VLAN 99.

### Why this matters

Here is the mismatch causing the failure. SW1 transmits VLAN 99 frames untagged across the trunk, but R1 expects incoming VLAN 99 frames to arrive tagged. Both sides of an 802.1Q trunk must agree on which VLAN is native.

## Undo the change on the trunk

Select the uplink interface to R1 and remove the custom native VLAN assignment. Prepending “no” to a configuration command removes the setting, restoring the switch default: native VLAN 1.

On SW1:

```
configure terminal
interface Ethernet0/0
no switchport trunk native vlan
end
```

### What you should see

The prompt changes to SW1(config-if)# while configuring the port, then returns to SW1#. Any console message beginning with %SYS-5-CONFIG_I simply notes the configuration update and can be ignored.

### Why this matters

You could also change R1’s subinterface to match SW1. However, SW1 was modified during last night’s maintenance window and the network worked previously, making reverting SW1 the cleaner and safer solution.

## Check the trunk again

Run the trunk verification command once more.

On SW1:

```
show interfaces trunk
```

### What you should see

The native VLAN on Et0/0 is 1 again. SW1 now transmits VLAN 99 frames with an 802.1Q tag, matching VLANs 10 and 20.

### Why this matters

Verify your configuration change on the switch before retesting the end devices. If pings still fail, you know the trunk settings are confirmed and you can look elsewhere.

## Prove that it’s fixed

Test the PC that was failing, followed by the PC that was working.

On MGMT_PC:

```
ping -c 4 192.168.99.1
```

On USER_PC:

```
ping -c 4 192.168.10.1
```

### What you should see

Four replies and 0% packet loss on both PCs. Every packet made it through.

### Why this matters

Your configuration change modified a trunk link shared by multiple VLANs. Testing USER_PC alongside MGMT_PC confirms your fix resolved the outage without disrupting other users.
