# Copying traffic and counting it

Reading time: 3 minutes

Suppose traffic slows on a busy highway and you need to know why. You have two tools: a camera photographing every car and passenger in full detail, or a toll ledger recording who entered, where they exited, and how many cars passed. In networking, **SPAN** is the camera copying full packets, while **NetFlow** is the ledger counting conversations.

**Local SPAN (Switched Port Analyzer)** mirrors frames from one or more **source** ports or VLANs to a **destination** port on the **same switch**, where a packet analyzer inspects full headers and payloads without interrupting live traffic. Pointing the session at the wrong source interface sends the wrong traffic (or silence) to your capture tool.

When the analyzer sits on a *different* switch, two extensions carry copies farther:

- **RSPAN (Remote SPAN):** copies frames into a dedicated **remote-span VLAN** riding across Layer 2 (the switching layer, which uses MAC addresses) trunks to the destination switch’s analyzer port. That VLAN must be explicitly marked as a remote-span VLAN (disabling MAC learning so the switch does not record source addresses on it) so mirrored copies cross trunks cleanly.
- **ERSPAN (Encapsulated Remote SPAN):** wraps mirrored packets in GRE (Generic Routing Encapsulation, a tunnel wrapper) over Layer 3 (routed IP networks) to cross routed links to a distant collector.

```networks
title: Packet mirroring (SPAN and RSPAN) vs flow summaries (Flexible NetFlow)
Switch A | Source port Gi0/1 | RSPAN VLAN 99 across trunk -> Switch B analyzer port
Edge Router | Interface with Flow Monitor | Flow Record + Flow Exporter -> Collector 192.0.2.50
caption: SPAN copies full packet payloads for deep inspection, while NetFlow exports lightweight conversation summaries.
```

Copying every byte of every packet works great for short troubleshooting sessions, but running full captures across an entire enterprise would drown links and storage. **NetFlow** (and **Flexible NetFlow**) solves this by counting conversations instead of copying payloads. A flow summary records key fields like source IP, destination IP, protocol, ports, and byte or packet counts, then ships compact summaries (commonly using NetFlow v9 or IPFIX, its open-standard successor, over UDP—a lightweight delivery protocol—such as port `2055`) to a collector.

**Flexible NetFlow** splits configuration into three modular pieces:

- **Flow record:** defines *what* to track (which header fields identify a conversation and which counters to collect).
- **Flow exporter:** defines *where* and *how* to send summaries (the collector’s IP address, transport port, and export protocol).
- **Flow monitor:** combines a flow record and a flow exporter, then gets applied to specific interfaces in the input or output direction.

If the exporter points to the wrong collector IP, or nobody applies the flow monitor to the active interface, the router never reports traffic to the collector server.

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

### How do RSPAN and ERSPAN differ when mirroring traffic to an analyzer on another device?

- [x] RSPAN carries mirrored frames across Layer 2 trunks in a dedicated VLAN, while ERSPAN wraps them in GRE to cross Layer 3 networks
- [ ] RSPAN works only on a single switch, while ERSPAN replaces trunks with UDP syslog messages
- [ ] RSPAN summarizes byte counts without payloads, while ERSPAN copies full packets on the same switch

Use local SPAN on one switch, RSPAN across switched Layer 2 trunks using a dedicated VLAN, and ERSPAN when mirrored packets must cross routed Layer 3 links inside GRE.

### In Flexible NetFlow, which component ties a flow record and a flow exporter together and is applied directly to an interface?

- [ ] The RSPAN session
- [ ] The flow collector
- [x] The flow monitor

A flow record defines what to measure and a flow exporter defines where to send it; the flow monitor binds those two together and activates them on an interface.

### In Flexible NetFlow, which details does the flow exporter define?

- [ ] Which interface receives the policy in the input or output direction
- [x] The collector’s IP address, transport port, and export protocol for sending summaries
- [ ] The dedicated trunk VLAN that disables MAC learning for mirrored frames

The flow exporter controls where and how NetFlow sends conversation summaries, while the flow record chooses what fields to collect and the flow monitor binds them to an interface.
