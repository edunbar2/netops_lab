# How a switch port protects itself

Reading time: 3 minutes

Locked doors protect a server room, yet access ports sit out at desks and hallways where anyone can plug in. Treat each access port like a reception desk at an office: visitors walk right up, so the switch needs clear rules for who may pass and what happens when someone brings the wrong gear.

Normally, when a device plugs in, spanning tree (a switch protocol that blocks loops) checks the port through its **listening** and **learning** states to prevent loops. That wait can slow down a PC joining the network. **PortFast** waves an expected visitor straight through, moving the port straight to **forwarding**. It still listens for switch messages, though. If another switch plugs into a PortFast port without a guard, the port falls back to normal spanning tree, and a brief loop can form before the switch reacts. So PortFast belongs only on ports facing end devices like PCs and printers.

To stop an unexpected switch at that desk, add **BPDU Guard**. Switches send **BPDUs** (Bridge Protocol Data Units), short control messages used to keep spanning tree loop-free. End devices don’t send BPDUs. If a BPDU arrives on a PortFast port with BPDU Guard enabled, the switch shuts that port down right away into the **err-disabled** state. Err-disabled is a software shutoff on that one port: traffic stops until you remove the stray switch and turn the port off and back on manually. If automatic recovery is configured, the switch can also retry after a timer.

Next, **port security** caps the guest list by limiting how many **MAC addresses** (the hardware address on each network card) a port will accept, often just one, or a few where a desk phone has a PC plugged into it. When an extra or unknown device sends frames (Ethernet packets), one of three **violation modes** applies:

- **protect:** drops frames from the extra device while approved devices keep working. No counter rises and no alert is sent.
- **restrict:** drops frames from the extra device, keeps approved devices working, raises the violation counter, and sends a log message (syslog) and monitoring alert (SNMP trap).
- **shutdown** (the default): puts the whole port into err-disabled, stops all traffic, raises the counter, and sends those same alerts.

Finally, **shutting down unused ports** is like locking empty desks. A spare jack that is turned off can’t accept an unplanned laptop or switch.

```networks
title: Access ports facing users on switch SW1
Active desk | 192.168.10.0/24 | SW1 port 1 | PC1 .10 | PortFast, BPDU Guard, port security
Empty jack | No device | SW1 port 2 | Shut down | Locked until needed
Rogue switch | Unauthorized | SW1 port 3 | BPDU arrives | Port goes err-disabled
caption: Each user-facing port gets rules matched to what belongs on that desk.
```

## Words to know

- **BPDU (Bridge Protocol Data Unit):** a message switches exchange to keep paths loop-free.
- **PortFast:** a setting that skips listening and learning so end devices connect right away.
- **BPDU Guard:** a rule that puts a PortFast port into err-disabled when a BPDU arrives.
- **Err-disabled:** a software shutoff state that stops traffic on a port after a violation.
- **MAC address:** the hardware address identifying a device on the local network.
- **Port security:** a cap on how many and which MAC addresses may use a port.

## Check yourself

### Why should PortFast be used only on ports connected to end devices?

- [ ] End devices cannot forward traffic over normal switch ports
- [x] Plugging another switch into a PortFast port can cause a brief loop before spanning tree reacts
- [ ] PortFast disables MAC address learning on the switch

PortFast moves a port straight to forwarding. It still listens for BPDUs, yet plugging in another switch can still create a brief loop while it reverts to normal spanning tree.

### What happens when a BPDU arrives on a PortFast port with BPDU Guard enabled?

- [ ] The port drops only the BPDU and keeps passing normal traffic
- [ ] The port turns into a trunk link automatically
- [x] The switch places the port into the err-disabled state

BPDU Guard treats any incoming BPDU on that edge port as an unexpected switch and puts the port into the err-disabled state.

### How does restrict mode differ from protect mode when an unauthorized MAC address sends frames?

- [x] Restrict counts and alerts on the violation while keeping the port up, whereas protect drops frames silently
- [ ] Restrict shuts down the whole port, whereas protect keeps it up
- [ ] Restrict lets the extra device stay online, whereas protect blocks it

Both drop only the unauthorized frames and leave the port up. Restrict also raises the violation counter and sends syslog and SNMP alerts, while protect stays silent.

### A desk port went err-disabled after a stray switch was plugged in. After removing it, how does the port normally recover?

- [ ] PortFast resets the port automatically after ten seconds by default
- [x] Turn the port off and back on manually, unless automatic recovery is enabled
- [ ] Unplug and replug the same cable twice to clear the state

An err-disabled port stays down until someone turns it off and back on manually, or until a configured automatic recovery timer expires.
