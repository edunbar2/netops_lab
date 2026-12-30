# Copying traffic and counting it

Reading time: 3 minutes

Suppose traffic slows on a busy highway and you need to know why. You have two tools: a camera photographing every car and passenger in full detail, or a toll ledger recording who entered, where they exited, and how many cars passed. In networking, **SPAN** is the camera copying full packets, while **NetFlow** is the ledger counting conversations.

**Local SPAN (Switched Port Analyzer)** mirrors frames from one or more **source** ports or VLANs to a **destination** port on the **same switch**, where a packet analyzer inspects full headers and payloads without interrupting live traffic. Pointing the session at the wrong source interface sends the wrong traffic (or silence) to your capture tool.

When the analyzer sits on a *different* switch, two extensions carry copies farther:

- **RSPAN (Remote SPAN):** copies frames into a dedicated **remote-span VLAN** riding across Layer 2 trunks to the destination switch’s analyzer port. That VLAN must be explicitly marked as a remote-span VLAN (disabling MAC learning on it) so mirrored copies cross trunks cleanly.
- **ERSPAN (Encapsulated Remote SPAN):** wraps mirrored packets in GRE over Layer 3 to cross routed links to a distant collector.

```networks
title: Packet mirroring (SPAN and RSPAN) vs flow summaries (Flexible NetFlow)
Switch A | Source port Gi0/1 | RSPAN VLAN 99 across trunk -> Switch B analyzer port
Edge Router | Interface with Flow Monitor | Flow Record + Flow Exporter -> Collector 192.0.2.50
caption: SPAN copies full packet payloads for deep inspection, while NetFlow exports lightweight conversation summaries.
```

Copying every byte of every packet works great for short troubleshooting sessions, but running full captures across an entire enterprise would drown links and storage. **NetFlow** (and **Flexible NetFlow**) solves this by counting conversations instead of copying payloads. A flow summary records key fields like source IP, destination IP, protocol, ports, and byte or packet counts, then ships compact summaries (commonly using NetFlow v9 or IPFIX over UDP, such as port `2055`) to a collector.

**Flexible NetFlow** splits configuration into three modular pieces:

- **Flow record:** defines *what* to track (which header fields identify a conversation and which counters to collect).
- **Flow exporter:** defines *where* and *how* to send summaries (the collector’s IP address, transport port, and export protocol).
- **Flow monitor:** combines a flow record and a flow exporter, then gets applied to specific interfaces in the input or output direction.

If the exporter points to the wrong collector IP, or nobody applies the flow monitor to the active interface, the router never reports traffic to the dashboard.

## Words to know

- **Local SPAN:** copying full packets from source ports or VLANs to an analyzer port on the same switch.
- **RSPAN:** mirroring packets across Layer 2 trunks using a dedicated remote-span VLAN.
- **ERSPAN:** mirroring packets across Layer 3 networks by encapsulating them in GRE.
- **NetFlow:** summarizing conversations (headers and counters) without copying packet payloads.
- **Flow record and exporter:** what fields Flexible NetFlow collects and which collector receives them.
- **Flow monitor:** the policy binding a record and exporter together and applied to an interface.

## Check yourself

### When would you choose SPAN instead of NetFlow?

- [ ] When you want lightweight long-term traffic volume reports across fifty routers
- [x] When you need full packet copies, including payloads, to inspect an application issue in detail
- [ ] When you want to synchronize device clocks across a campus

SPAN duplicates complete packets for deep inspection in a packet analyzer. NetFlow tracks only conversation metadata and counters without payloads.

### What special requirement makes an RSPAN VLAN carry mirrored frames properly across trunks between switches?

- [x] The VLAN must be explicitly configured as a remote-span VLAN so normal MAC learning is disabled on it
- [ ] The VLAN must have an IPv4 address assigned on every access port
- [ ] The VLAN must be blocked on all trunk links between the switches

RSPAN relies on a dedicated VLAN marked with the remote-span attribute so switches flood the mirrored copies across trunks toward the destination switch without learning MAC addresses on that VLAN.

### In Flexible NetFlow, which component ties a flow record and a flow exporter together and is applied directly to an interface?

- [ ] The RSPAN session
- [ ] The flow collector
- [x] The flow monitor

A flow record defines what to measure and a flow exporter defines where to send it; the flow monitor binds those two together and activates them on an interface.

### A router has a valid flow record and flow monitor applied to its uplink, yet the NetFlow collector receives nothing. Which misconfiguration explains this?

- [ ] The switch connected to the router does not have an RSPAN VLAN
- [x] The flow exporter points to the wrong destination IP address for the collector
- [ ] NetFlow cannot monitor IPv4 traffic unless encryption is enabled

Even with a proper flow record and interface monitor, summaries go to the wrong place if the flow exporter’s destination address does not match the actual collector.
