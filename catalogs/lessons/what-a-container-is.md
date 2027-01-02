# What a container is

Reading time: 3 minutes

Moving an application between servers often fails because of missing libraries or mismatched versions. A **container** bundles an application with its libraries into one portable, isolated package.

Think of containers like standardized shipping containers stacked on one cargo ship. A traditional **virtual machine (VM)** gives each shipment its own complete ship, with a full guest operating system and kernel (the core of the Linux system). Containers share the same ship instead: they **share the host’s Linux kernel**, so they start in seconds and use far less memory and disk space than VMs.

The host kernel keeps containers separated and fair using two features:

- **Namespaces:** isolate what each container sees (its own processes, network interfaces, and filesystem tree).
- **cgroups (control groups):** cap how much CPU, memory, and disk bandwidth a container may use.

It also helps to separate the blueprint from the running copy:

- **Image:** a read-only template holding the packaged app and its libraries.
- **Container:** a running (or stopped) instance launched from an image, with a thin writable layer for temporary changes.

```networks
title: How Podman (container engine) runs on Red Hat Enterprise Linux (RHEL) 9
Virtual machines | Separate guest OS and kernel | Heavier memory and slower boot
Podman containers | Share host Linux kernel | Namespaces isolate | cgroups limit resources
Data and lifecycle | Volumes or bind mounts keep data | Port publishing exposes host ports | Managed by systemd (service manager) or Quadlet
caption: Containers share the host kernel for speed, while storage mounts, published ports, and systemd make them durable.
```

Because a container’s writable layer disappears when you replace the container, persistent data belongs outside it. A **volume** or **bind mount** maps host storage into the container so databases and uploads survive upgrades. Because each container has an isolated network, **port publishing** forwards a host port (such as `8080`) into the container so clients can reach the app.

On Red Hat Enterprise Linux (RHEL) 9, **Podman** runs **daemonless** (no central root background service required) and supports **rootless** containers under regular user accounts. Because manually started containers do not return after a reboot or crash, administrators connect Podman to **`systemd`** (the Linux service manager), using unit files (service definitions) or RHEL 9’s **Quadlet** files, so containers start automatically at boot and restart if they fail.

## Words to know

- **Container:** an isolated package bundling an app and its libraries while sharing the host Linux kernel.
- **Namespaces and cgroups:** kernel features that isolate a container’s view (namespaces) and cap its resources (cgroups).
- **Image:** a read-only template used to create containers.
- **Volume / bind mount:** host storage mapped into a container so data survives container replacement.
- **Port publishing:** forwarding a host port to a container port so external clients can connect.
- **Podman:** RHEL 9’s daemonless container engine supporting root and rootless containers.
- **Quadlet:** RHEL 9’s Podman integration that turns container definitions into `systemd` services.

## Check yourself

### Why do containers usually start faster and consume less memory than full virtual machines?

- [ ] Containers run without any Linux kernel at all
- [x] Containers share the host Linux kernel instead of booting a separate guest operating system for each workload
- [ ] Containers cannot store files or use network ports

A virtual machine boots an entire guest operating system and kernel. A container packages only the app and its libraries on top of the host’s shared Linux kernel, avoiding that overhead.

### What is the difference between a container image and a container?

- [x] An image is a read-only template, while a container is an instance launched from that image with a writable layer
- [ ] An image runs only in virtual machines, while a container runs only on bare metal
- [ ] An image stores persistent user data, while a container holds only network settings

You can launch many containers from the same read-only image. Each container gets its own thin writable layer for runtime changes.

### You plan to replace a container with a newer version of its image without losing stored application data. Which feature keeps that data safe?

- [ ] Port publishing
- [ ] Linux namespaces
- [x] A volume or bind mount stored outside the container’s temporary writable layer

A container’s writable layer is discarded when the container is removed. Mounting a volume or bind mount from the host keeps persistent data intact across replacements.

### Why do administrators connect Podman containers to systemd using unit files or Quadlet on RHEL 9?

- [ ] Because Podman cannot start a container manually from the command line
- [x] So containers start automatically at boot and restart if they crash
- [ ] Because systemd is required to give a container its own guest Linux kernel

Because Podman is daemonless, containers started by hand will not automatically return after a reboot or crash. Integrating them with systemd or Quadlet gives them boot autostart and crash recovery.
