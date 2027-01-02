# Virtual machines, virtual switches, LISP and VXLAN

Reading time: 3 minutes

Picture a large campus office building managed by one superintendent. Instead of giving every team its own standalone house, the building splits into private suites that share the same roof, power, and street entrance. Virtualization brings that model to data centers, and overlay protocols like **LISP** and **VXLAN** let those suites keep working seamlessly even when they move between buildings.

Inside one physical server, a **hypervisor** acts as the building superintendent, dividing CPU, memory, and storage among isolated **virtual machines (VMs)**. Hypervisors come in two types:

- **Type 1 (bare-metal):** installs directly on physical server hardware with no host operating system underneath. Data centers use Type 1 for high performance and efficiency.
- **Type 2 (hosted):** runs as an application on top of a regular operating system like Windows, macOS, or Linux. Engineers use Type 2 on laptops for testing and labs.

Each VM gets one or more **virtual NICs (vNICs)**, like each suite’s front door. Inside the hypervisor, a **virtual switch (vSwitch)** acts as the hallway switchboard: it connects VM vNICs to each other on the same server and bridges them out through the server’s **physical network interface cards (NICs)** to the physical network switch.

```networks
title: Virtualized hosts connected by LISP or VXLAN overlays
Server 1 (Type 1 Hypervisor) | VM-A & VM-B vNICs | vSwitch -> Physical Uplink
Layer 3 Underlay (ordinary routed network) | Routes outer IP packets between hosts | 198.51.100.1 to 198.51.100.2
Overlay Fabric | VXLAN tunnel endpoint (VTEP, UDP 4789, 24-bit VNI) | LISP (EID mapped to RLOC)
caption: Virtual switches link VMs to physical uplinks while overlays decouple workloads from physical location.
```

Once thousands of VMs start moving between racks and buildings, traditional networks hit two limits: IP addresses normally tie a host to one subnet, and standard 12-bit VLAN tags allow only 4,094 isolated segments. Two overlay technologies (virtual networks built on top) solve those limits across a Layer 3 underlay (the ordinary routed network carrying outer packets):

- **LISP (Locator/ID Separation Protocol):** separates *who* a device is from *where* it sits, like a campus directory matching a permanent name to a current building. A host’s **Endpoint Identifier (EID)** stays the same if the VM moves, while its **Routing Locator (RLOC)** names the edge router currently hosting it. Edge routers register mappings with a **Map-Server**, look them up via a **Map-Resolver** (UDP 4342), and wrap packets from RLOC to RLOC (UDP 4341).
- **VXLAN (Virtual eXtensible LAN):** extends Layer 2 Ethernet across a Layer 3 network by wrapping each Ethernet frame inside a **UDP packet on port 4789**. **VXLAN Tunnel Endpoints (VTEPs)** perform the wrapping and unwrapping, stamping every frame with a **24-bit VNI (VXLAN Network Identifier)** that supports over 16 million isolated virtual networks.

## Words to know

- **Type 1 and Type 2 hypervisors:** bare-metal virtualization on hardware versus hosted virtualization inside an OS.
- **vSwitch and vNIC:** the hypervisor’s software switch and each VM’s virtual network adapter.
- **LISP (EID and RLOC):** separating endpoint identity (EID) from current network location (RLOC).
- **Map-Server and Map-Resolver:** LISP directory services storing and answering EID-to-RLOC lookups.
- **VXLAN (UDP 4789):** encapsulating Layer 2 Ethernet frames inside UDP packets over Layer 3.
- **VTEP and 24-bit VNI:** the VXLAN tunnel endpoint and the 24-bit ID supporting over 16 million segments.

## Check yourself

### What is the key difference between a Type 1 hypervisor and a Type 2 hypervisor?

- [x] A Type 1 hypervisor runs directly on physical server hardware, while a Type 2 hypervisor runs on top of an existing operating system
- [ ] A Type 1 hypervisor supports only one VM, while a Type 2 hypervisor supports unlimited VMs
- [ ] A Type 1 hypervisor replaces physical switches, while a Type 2 hypervisor replaces routers

Type 1 (bare-metal) hypervisors sit directly on hardware for production data centers. Type 2 (hosted) hypervisors run as software inside a host OS, making them convenient for personal labs.

### What role does a virtual switch (vSwitch) play inside a hypervisor?

- [ ] It replaces the Map-Server in a LISP network
- [x] It connects virtual machine vNICs to each other and to the server’s physical uplinks
- [ ] It assigns public IPv4 addresses to physical switches

A vSwitch forwards frames between VMs on the same host and bridges their virtual NICs out through the server’s physical network adapters.

### In LISP, what is the difference between an EID and an RLOC?

- [ ] An EID is a MAC address, while an RLOC is a VLAN number
- [ ] An EID identifies the physical switch port, while an RLOC identifies the TCP application port
- [x] An EID identifies the endpoint itself, while an RLOC identifies the current network location of the router hosting it

LISP decouples identity from location: the EID stays with the workload as its identity, while the RLOC points to the router where that workload currently lives.

### How does VXLAN overcome the 4,094-segment limit of traditional VLANs while crossing a Layer 3 network?

- [ ] It shrinks Ethernet frames to remove MAC addresses completely
- [x] It encapsulates Layer 2 frames inside UDP port 4789 packets and tags segments with a 24-bit VNI
- [ ] It runs spanning tree across every WAN router on the internet

VXLAN wraps Ethernet frames in UDP (port 4789) between VTEPs over Layer 3, and its 24-bit VNI expands isolated Layer 2 segments from 4,094 to over 16 million.
