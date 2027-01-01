# What SD-WAN and SD-Access change

Reading time: 3 minutes

Configuring routers and switches one box at a time works in a small office. Across fifty branches, it is like running a chain of coffee shops where managers drive store to store rewriting paper rule binders by hand. Changes crawl, configs drift apart, and one typo quietly breaks a site.

**Controller-based networking** replaces those binders with a central recipe book and dispatcher. It splits the network into jobs:

- **Control plane:** the brain that decides which paths and policies traffic should follow.
- **Data plane:** the local hardware that actually forwards packets, just as baristas still make every drink on site. If a controller goes unreachable briefly, devices keep forwarding with the rules they already learned, though new changes wait.
- **Underlay:** the physical transport underneath, like public roads connecting the shops (broadband, MPLS, or routed campus switches).
- **Overlay:** the virtual network built on top, like the chain’s delivery map carried over tunnels (packets wrapped inside other packets) so sites behave consistently across any road.

**SD-WAN** applies this model between branches. Instead of leaving backup links idle, branch routers steer apps across mixed links (broadband, MPLS, or cellular) based on loss, delay, or cost. Cisco’s current **Catalyst SD-WAN** splits central jobs across three roles (older names in parentheses):

- **Catalyst SD-WAN Manager** (vManage): the dashboard for templates, policies, and monitoring.
- **Catalyst SD-WAN Controller** (vSmart): the control plane sharing routes and policy rules.
- **Catalyst SD-WAN Validator** (vBond): the orchestrator that authenticates devices and introduces them to Manager and Controllers.

At each site, **WAN Edge routers** carry the data plane traffic.

```networks
title: Controller-based roles across WAN and campus
WAN (SD-WAN) | Manager (templates, monitoring) | Controller (routes, policy) | Validator (onboarding) | WAN Edge (forwarding)
Campus (SD-Access) | Catalyst Center (automation, policy) | LISP (locations) | TrustSec (role tags) | VXLAN (forwarding)
caption: Central tools decide and distribute the rules; edge hardware still forwards every packet.
```

**SD-Access** brings the same central model inside a campus, managed by **Cisco Catalyst Center** (formerly DNA Center). Three pieces build the **campus fabric**:

- **LISP** (control plane) separates identity (a device’s IP or MAC address) from location (the switch where it plugs in), like a directory tracking which shop a regular visited today.
- **VXLAN** (data plane) wraps packets in tunnels over the routed underlay so networks follow endpoints across the building.
- **TrustSec** (policy plane) stamps each packet with a role-based **Security Group Tag** carried inside the VXLAN header, so rules follow the user or device role instead of fixed IP lists.

The tools change, yet engineering basics do not. Packets still obey IP routing, subnets, gateways, DNS, and firewalls. A bad cable, wrong MTU (maximum packet size), or miswritten policy still breaks traffic, just at bigger scale when pushed from one dashboard.

## Words to know

- **Control plane:** the part of a network that decides paths and policies.
- **Data plane:** the hardware that actually forwards packets along those paths.
- **Underlay:** the physical transport links carrying traffic underneath.
- **Overlay:** the virtual network and tunnels built on top of the underlay.
- **Campus fabric:** an automated campus network where switches share one overlay managed centrally.
- **Security Group Tag:** a TrustSec label marking a user or device role for policy enforcement.

## Check yourself

### In a controller-based network, what does the control plane decide?

- [x] Which paths and policies traffic should follow
- [ ] Which physical cable color goes into each switch port
- [ ] How much electrical power each router draws

The control plane computes and distributes routing and policy decisions. The data plane handles forwarding actual packets on each device.

### How do the underlay and overlay relate?

- [ ] The overlay is the physical fiber, and the underlay is the web dashboard
- [x] The underlay is the physical transport network, and the overlay is the virtual network built on top
- [ ] They are two names for the same single backup link

The underlay provides basic IP transport across physical links, while the overlay builds virtual tunnels and policies over that transport.

### Which Cisco Catalyst SD-WAN component authenticates new devices and helps them find the Manager and Controllers?

- [ ] Catalyst SD-WAN Manager
- [ ] Catalyst SD-WAN Controller
- [x] Catalyst SD-WAN Validator

The Validator handles initial authentication and orchestration, introducing edge routers and controllers to each other.

### In Cisco SD-Access, what job does TrustSec perform?

- [ ] It replaces the physical fiber links between buildings
- [ ] It assigns IP addresses to switches in the underlay
- [x] It tags traffic by role so security policies follow users and devices

TrustSec attaches a Security Group Tag inside the VXLAN header so policy rules match roles instead of fixed IP lists.
