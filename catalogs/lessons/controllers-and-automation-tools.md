# Controllers and automation tools

Reading time: 3 minutes

Running a modern airline would be impossible if dispatchers had to climb into every cockpit one by one to hand over flight plans. Instead, a central flight-operations center takes high-level schedule goals from the business, turns them into coordinated instructions for every aircraft, and checks that every plane stays on course. Modern networks move beyond box-by-box command-line (CLI) management in much the same way using **network controllers** and **configuration management tools**.

Logging into hundreds of switches individually invites typos and **configuration drift**, where devices slowly fall out of sync. A **central network controller** gives engineers one place to define policy across the whole fabric while switches and routers keep forwarding packets underneath.

Controllers sit between higher-level applications and physical network gear using two sets of interfaces:

- **Northbound APIs** face upward toward administrators, dashboards, ticketing systems, and custom scripts, typically using REST (a web style of API that uses HTTP requests) over HTTPS.
- **Southbound APIs** face downward from the controller to the network devices, using protocols such as NETCONF, RESTCONF, OpenFlow, or vendor-specific control channels to push configurations and collect state.

**Intent-Based Networking (IBN)** builds on this controller model. Rather than writing step-by-step commands for every switch, an engineer declares the desired outcome (the **intent**), such as keeping guest traffic isolated from finance servers. The controller translates that intent into device configurations automatically and uses continuous assurance telemetry (live status data the devices send back) to verify the live network still matches the intent.

```networks
title: How a network controller bridges intent and hardware
Apps and admins | Northbound API (REST over HTTPS) | Define policy and intent
Network controller | Central management brain | Translates intent and checks compliance
Switches and routers | Southbound API (NETCONF, RESTCONF, OpenFlow) | Apply config and forward packets
caption: Northbound APIs face people and software; southbound APIs program the network devices.
```

Alongside controllers, teams use configuration management tools to keep devices and servers consistent. They generally follow one of two architectures:

- **Agentless push (Ansible):** a control node reads human-readable **YAML** files called **playbooks** and pushes changes directly to managed devices over standard **SSH** (or device APIs). Because routers and switches rarely run third-party background software, Ansible’s agentless design fits network gear especially well.
- **Agent-based pull (Puppet and Chef):** a lightweight software **agent** installed on each managed host periodically checks in with a central server over HTTPS to pull desired configurations (written in Puppet’s own configuration language, or DSL, or Chef’s Ruby scripts).

Good automation tools share one essential safety trait: **idempotency**. An idempotent playbook or manifest ends in the same state whether you run it once or ten times. If an NTP server or VLAN is already configured properly, the tool leaves it alone instead of adding duplicates or causing disruption.

## Words to know

- **Northbound API:** the controller interface facing administrators, dashboards, and external apps.
- **Southbound API:** the controller interface programming network devices via NETCONF, RESTCONF, or OpenFlow.
- **Intent-Based Networking (IBN):** translating high-level goals into device configs and continuously verifying compliance.
- **Agentless push:** Ansible’s model, pushing tasks over SSH or APIs with no agent on targets.
- **Agent-based pull:** Puppet and Chef’s model, where an on-host agent polls a server for configs.
- **Idempotency:** running an automation task repeatedly leaves the system in the same desired state without duplicate changes.

## Check yourself

### In a controller-based network architecture, what is the role of the southbound API?

- [ ] It lets external ticketing apps and dashboards query the controller
- [x] It lets the controller program and collect state from switches and routers underneath
- [ ] It replaces Ethernet cables between access switches

Southbound APIs (like NETCONF, RESTCONF, and OpenFlow) connect the controller downward to managed network devices, while northbound APIs face applications and admins.

### Why does Ansible’s agentless push model work especially well for managing routers and switches?

- [x] It connects over standard SSH or APIs without requiring third-party agent software on each network device
- [ ] It stores configurations inside a router’s candidate datastore automatically without login credentials
- [ ] It requires every switch to poll a central server every thirty minutes

Traditional routers and switches generally cannot host third-party background agents, so pushing YAML playbooks over existing SSH or APIs is a natural fit.

### How do Puppet and Chef typically deliver configuration updates to managed nodes?

- [ ] An administrator manually pastes Ruby scripts into each device’s console port
- [ ] A control node pushes plain CLI commands over Telnet with no agent installed
- [x] An agent on each managed node periodically checks in with a central server to pull desired configurations

Puppet and Chef are built around an agent-based pull model where nodes fetch and enforce their target state from a central server.

### What does it mean when an Ansible playbook is idempotent?

- [ ] It runs only once and then deletes itself from the control node
- [x] Running the playbook multiple times results in the same desired device state with no extra changes once compliant
- [ ] It skips authentication checks on the second run

Idempotency ensures safe repeatability: if the target already matches the desired configuration, running the playbook again makes zero changes.
