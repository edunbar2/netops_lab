# Why some traffic goes first

Reading time: 3 minutes

When a link stays quiet, packets cruise straight through. Once too much arrives at once, you have **congestion**. Think of a toll plaza feeding one narrow bridge. **Quality of service (QoS)** chooses who crosses first when space runs short.

Congestion creates three problems:

- **Delay:** time spent waiting to cross the bridge.
- **Jitter:** uneven gaps between arriving packets, like cars bunching up and then leaving a pause.
- **Packet loss:** packets dropped when the waiting lane fills up.

Live voice suffers first. A file download can pause and ask for missing pieces again. Real-time voice cannot wait for a missing syllable to be re-sent. It tolerates tiny amounts of delay, jitter, and loss, but much more makes speech lag, sound choppy, or cut out.

Devices handle this by sorting traffic into classes (**classification**) and stamping priority labels (**marking**) in headers so later hops do not have to re-inspect everything:

- **CoS (Class of Service):** a 3-bit tag (`0` to `7`) inside the **802.1Q VLAN tag** (a small label added to each Ethernet frame) at Layer 2 (switch level). Voice is commonly `5`. It travels only on tagged links and vanishes if a router strips the tag.
- **DSCP (Differentiated Services Code Point):** a 6-bit label (`0` to `63`) inside the **IP header** at Layer 3 (IP level). It survives across routers. Voice is commonly **EF** (Expedited Forwarding, `46`).

Toll staff would not let drivers stick emergency decals on their own windshields, and switches do not blindly trust user tags. The **trust boundary** is where the network starts trusting markings. A **PC** is untrusted because an app could mark downloads as urgent and starve calls, so the switch resets its tags to `0`. A managed **IP phone** may be trusted (when the switch recognizes and trusts it) because IT controls it and it marks voice accurately, while a PC behind the phone stays untrusted.

```networks
title: Trust boundary and QoS labels from desk to WAN
User desk | PC (untrusted, reset to 0) | IP phone (voice CoS 5, DSCP EF 46)
Access switch | Data VLAN 10 (192.0.2.0/24) | Voice VLAN 20 (for phones) (198.51.100.0/24)
WAN router | Keeps DSCP across Layer 3 | Priority queue sends voice first
caption: Markings apply from the trust boundary onward, and QoS decides order only during congestion.
```

During congestion, **queuing** sorts outgoing packets into separate waiting lanes. A priority lane sends voice ahead of bulk data, though lower lanes wait longer.

Devices also limit speed in two ways:

- **Policing** enforces a hard cap immediately, dropping excess packets or re-marking them lower.
- **Shaping** holds excess packets in a buffer (a waiting queue) and releases them steadily to smooth sudden bursts. That adds delay, and packets still drop if the buffer fills.

Most importantly, **QoS does not add bandwidth**. Express lanes never widen the bridge. If urgent traffic fills the link, QoS cannot create room; it only decides what goes first and what waits or drops.

## Words to know

- **Congestion:** more traffic arriving than a link can send.
- **Delay and jitter:** wait time, and uneven arrival gaps.
- **Packet loss:** packets dropped when a buffer overflows.
- **CoS and DSCP:** Layer 2 (VLAN tag) and Layer 3 (IP header) priority labels.
- **Trust boundary:** where the network starts trusting markings.
- **Queuing:** separate waiting lanes for outgoing packets during congestion.
- **Policing and shaping:** dropping or re-marking excess packets now versus buffering them.

## Check yourself

### Why does live voice suffer more than a file download during congestion?

- [ ] Voice packets always carry more data than file downloads
- [x] Voice is real-time and cannot pause for resent packets or uneven arrival gaps
- [ ] Switches automatically block voice whenever a link gets busy

Voice cannot wait for missing syllables to be re-sent, and uneven spacing makes speech sound choppy. File downloads can pause and recover more easily.

### Where does a Class of Service (CoS) marking live?

- [ ] Inside the Layer 3 IP header, so it survives every router hop
- [x] Inside the 3-bit priority field of an 802.1Q VLAN tag at Layer 2
- [ ] Inside the TCP port number of an application

CoS sits in the 802.1Q VLAN tag on tagged Ethernet links. DSCP is the Layer 3 label inside the IP header that crosses routers.

### Why might an access switch trust markings from a managed IP phone while refusing to trust a PC?

- [x] Software on a PC could fake high-priority tags, whereas a managed phone marks voice accurately
- [ ] PCs cannot send packets that contain IP headers
- [ ] IP phones bypass the switch and plug straight into the WAN router

If a switch trusts a PC, any app could label bulk traffic as urgent and crowd out calls. A managed phone is controlled by IT to mark its voice traffic properly.

### What is the key difference between traffic policing and traffic shaping?

- [ ] Policing adds extra link bandwidth, while shaping removes VLAN tags
- [x] Policing drops or re-marks excess packets right away, while shaping buffers them to smooth bursts
- [ ] Policing works only on Layer 2 links, while shaping works only on voice traffic

Policing cuts off excess traffic immediately by dropping or re-marking it. Shaping delays excess packets in a buffer so they leave at a steadier pace.
