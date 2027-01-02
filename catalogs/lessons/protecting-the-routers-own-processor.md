# Protecting the router’s own processor

Reading time: 3 minutes

Think of a router like a busy airport. Automated baggage belts move millions of suitcases straight from one plane to another without asking a single human for help. Up in the tower, air-traffic controllers coordinate flight paths so planes stay safely spaced. Down the hall, the manager’s office handles staff schedules and inspections. A router divides its work into those same three planes:

- **Data plane:** forwards ordinary user packets from one interface to another at line speed in dedicated hardware, never bothering the router’s main processor.
- **Control plane:** runs on the router’s CPU to build and maintain routing and neighbor tables using protocols like OSPF (IP protocol 89), BGP (TCP port 179), and ARP.
- **Management plane:** handles direct administration and monitoring traffic aimed at the router itself, such as SSH, SNMP, NTP, and syslog.

Because the data plane runs in specialized hardware, a router can push gigabits of transit traffic effortlessly. The CPU, however, handles far fewer packets per second. If a flood of pings, port scans, or malformed packets is addressed directly to the router’s own IP addresses, every packet gets sent up (punted) to the CPU. Once the processor hits full load, it cannot answer legitimate routing hellos or keepalives in time, and the entire network starts dropping routes.

**Control Plane Policing (CoPP)** acts like a metered security queue outside the airport tower. It inspects traffic destined for the router’s processor and limits how fast each category may enter, leaving transit data-plane traffic completely untouched.

CoPP uses standard Modular QoS (quality-of-service) building blocks applied inbound to the router’s control plane:

- **Access lists** identify specific traffic types, such as BGP, OSPF, SSH, or ICMP.
- **Class maps** group those matched flows into named traffic classes.
- **A policy map** assigns a rate limit (**policing**) to each class, transmitting traffic that stays within the rate and dropping excess bursts, along with a catch-all default class for unclassified packets.

```networks
title: How traffic splits across router planes
User transit packets | Data plane (hardware) | Forwarded directly, bypasses CoPP
OSPF and BGP packets | Control plane (CPU) | Checked by CoPP class and rate limit
SSH and SNMP sessions | Management plane (CPU) | Checked by CoPP class and rate limit
caption: CoPP polices packets aimed at the router’s CPU without slowing transit forwarding.
```

Because CoPP sits directly in front of the CPU, a small mistake has big consequences. If an access list or class map accidentally puts a critical routing protocol like BGP (TCP port 179) or OSPF into a drop action or a rate limit far too tight, the router’s own policy starves those sessions. Interfaces stay physically up and transit pings may even work for a moment, while neighbor sessions (adjacencies) flap or vanish until the CoPP policy is fixed.

## Words to know

- **Data plane:** the hardware path that forwards transit user packets through a router.
- **Control plane:** the CPU-driven protocols, such as OSPF and BGP, that learn and share network topology.
- **Management plane:** administrative and monitoring protocols, like SSH, SNMP, and syslog.
- **Control Plane Policing (CoPP):** rate-limiting rules applied to packets headed for a router’s CPU.
- **Class map:** a filter rule that groups matching traffic into a named category for a policy.
- **Policy map:** a set of actions, such as policing rate limits, applied to each class map.

## Check yourself

### Which router plane forwards regular user traffic from an incoming port to an outgoing port in hardware?

- [x] Data plane
- [ ] Control plane
- [ ] Management plane

The data plane handles transit forwarding in dedicated hardware so routine user packets do not burden the CPU.

### What is the primary purpose of Control Plane Policing?

- [ ] Encrypting SSH and SNMP management sessions
- [x] Rate-limiting traffic sent to the router’s CPU so floods cannot starve vital protocols
- [ ] Blocking all transit traffic between user VLANs

CoPP protects the router’s processor by classifying and rate-limiting packets destined for the router itself while leaving transit forwarding alone.

### In a CoPP configuration, what does a class map do?

- [ ] It sets the maximum packets per second for an interface
- [ ] It assigns an IP address to the control plane
- [x] It groups specific types of traffic so a policy map can apply policing rules to them

Class maps match and group traffic (often using access lists), and the policy map defines the rate limits or drop actions for each class.

### In a CoPP policy map that drops excess traffic, how are packets handled relative to the class’s rate limit?

- [x] Traffic within the allowed rate is transmitted, while excess bursts above the limit are dropped
- [ ] Traffic within the allowed rate is dropped, while excess bursts bypass the CPU in hardware
- [ ] Every packet is queued indefinitely until the CPU is completely idle

Policing transmits traffic conforming to the configured rate limit and drops excess bursts when configured to do so. Unclassified packets fall into the catch-all default class.
