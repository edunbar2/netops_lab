# How several links act as one

Reading time: 3 minutes

Suppose two switches are busy and you add a second cable between them for extra room. On its own, that cable gives no extra capacity. **Spanning tree** sees two paths between the same switches, fears a **loop**, and blocks one link as a backup. Think of cables like lanes on a bridge: spanning tree closes the extra lane unless both switches treat the lanes as one bridge.

An **EtherChannel** (also called a **port-channel** or **link aggregation**) bundles several physical cables into one logical link. Spanning tree sees one path, so it leaves every member lane open.

There’s a catch in the bridge picture: one car can’t drive across two lanes at once. Switches assign each conversation (called a **flow**) using a **hash**, a quick math check on packet fields such as MAC addresses, IP addresses, or port numbers. Keeping one flow on one link keeps its frames in order. So two 1 Gbps links carry up to 2 Gbps across many flows, yet one single file transfer still tops out at 1 Gbps.

To agree on which cables belong together, switches commonly run **LACP** (**Link Aggregation Control Protocol**, IEEE 802.1AX, formerly 802.3ad). Each port picks a negotiating mode:

- **active:** speaks first and sends LACP messages to form the bundle.
- **passive:** listens quietly and replies only when the other side speaks first.

**Active with active** forms a bundle, and **active with passive** forms one too. **Passive with passive** doesn’t form, because neither side starts talking. Static **on** mode doesn’t run LACP or negotiate at all. It pairs only with **on**; mixing **on** with **active** or **passive** won’t form, and skipping negotiation removes checks that catch miswired links. In that mix, the **on** side still treats its cables as one link while the other side doesn’t, which can cause trouble.

```networks
title: Two switches with two 1 Gbps links between them
Bundle Po1 | Two 1 Gbps links | SW1 to SW2 | Link 1: flow A | Link 2: flow B
No bundle | Two 1 Gbps links | SW1 to SW2 | Link 1: forwarding | Link 2: blocked by STP
caption: An EtherChannel keeps both lanes open, while each flow still rides on one link.
```

Just as bridge lanes need the same speed limit and rules, every member port must **match**: **speed**, **duplex** (full duplex), **access or trunk mode**, **VLAN settings** (the access VLAN, or **native VLAN** and **allowed VLAN list** on trunks), and trunk tagging if configurable. LACP leaves mismatched ports out of the bundle rather than passing broken traffic.

If one member link fails, its traffic shifts onto the remaining active links. By default, as long as one link stays up, the EtherChannel stays up too. Spanning tree still sees one bridge, so no blocked link has to take over. Total capacity simply drops by one lane.

## Words to know

- **EtherChannel:** a logical link formed by bundling several physical switch ports together.
- **Flow:** one conversation between two endpoints, pinned to one member link.
- **Hash:** a calculation on packet fields that picks which member link carries a flow.
- **LACP (Link Aggregation Control Protocol):** the standard protocol switches use to negotiate and verify a bundle.
- **Static on mode:** a mode that forces ports into a bundle with no negotiation.

## Check yourself

### Two switches share a four-link EtherChannel of 1 Gbps cables. What is the top speed of one single file transfer across it?

- [ ] 4 Gbps, because each frame is split across all four cables
- [x] 1 Gbps, because each flow rides on one member link
- [ ] 2 Gbps, because spanning tree blocks half of the links

Switches hash each flow onto one member link to keep frames in order. Four 1 Gbps links boost total capacity across many flows, not one single flow.

### Which LACP mode pairing will fail to form an EtherChannel?

- [ ] Active on one side and active on the other
- [ ] Active on one side and passive on the other
- [x] Passive on one side and passive on the other

At least one side must be active to send the first LACP message. Two passive ports wait for each other and never negotiate.

### Switch A uses static on mode and Switch B uses LACP active mode. What happens?

- [x] No bundle forms because static on does not negotiate with LACP
- [ ] They bundle normally because active adapts to static on
- [ ] They bundle at half duplex to stay compatible

Static on sends no LACP messages at all, so an active peer never hears a reply and the bundle does not form.

### One cable inside a healthy three-link EtherChannel is unplugged. What happens?

- [ ] The entire EtherChannel shuts down until the cable returns
- [x] Traffic moves to the two remaining links and the logical bundle stays up
- [ ] Spanning tree blocks the other two links to prevent a loop

Traffic shifts to the surviving links, and by default the bundle stays up so spanning tree keeps forwarding without recalculating.
