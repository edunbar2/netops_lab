# Rocky 9 lab image

The server in the RHEL9 Operations labs runs Rocky Linux 9. It is free to download, and `nmcli`, systemd, firewalld, SELinux and Podman work as they do on RHEL 9.

The labs have no internet access, so the packages they need must already be in the image. This page describes how to make such an image once. You need a GNS3 server with a cloud (NAT) node for internet access.

## 1. Get the official image

Download the newest `Rocky-9-GenericCloud-Base` image for x86_64 from <https://download.rockylinux.org/pub/rocky/9/images/x86_64/> and check it against the `CHECKSUM` file on the same page. Work on a copy, and keep the original to rebuild from.

## 2. Make a first boot disk

The official image has no password. It reads one from a small disk on its first boot. Create `user-data`:

```yaml
#cloud-config
users:
  - name: cloud-user
    groups: [adm, systemd-journal]
    sudo: ["ALL=(ALL) NOPASSWD:ALL"]
    shell: /bin/bash
    lock_passwd: false
    plain_text_passwd: redhat
```

Create `meta-data` with the line `instance-id: netops-lab`, and put both files on a disk named `cidata`:

```bash
genisoimage -output rocky-cloud-init.iso -volid cidata -joliet -rock user-data meta-data
```

This password is public. Use the image only in isolated labs.

## 3. Install the lab packages

In GNS3, create a QEMU node with the copied image as its first disk and the first boot disk as its CD-ROM. Turn off **Use as a linked base VM**, so that the changes go into the image itself. Never do this with an image that other projects already use. Connect the node to a NAT node, start it, and log in as `cloud-user`:

```bash
sudo dnf -y install firewalld httpd podman tcpdump bind-utils traceroute nmap-ncat
sudo podman pull registry.access.redhat.com/ubi9/httpd-24
sudo systemctl disable --now firewalld
```

chrony, rsyslog and the SELinux tools are part of the official image.

## 4. Clean up and switch off

```bash
sudo touch /etc/cloud/cloud-init.disabled
sudo sed -i '/HWADDR/d' /etc/sysconfig/network-scripts/ifcfg-eth0
sudo rm -f /etc/ssh/ssh_host_*
sudo truncate -s 0 /etc/machine-id
sudo poweroff
```

Without cloud-init the server starts in about half a minute, because it no longer waits for a DHCP server. The `HWADDR` line would tie the network settings to this one machine. The last two files are made again on every server's first boot, so that no two servers share them.

## 5. Create the template

Create a QEMU template with these settings:

| Setting | Value |
|---|---|
| Name | `Rocky9` |
| RAM | 2048 MB (the labs use less than 500 MB, and 1024 MB also works) |
| CPUs | 2 |
| Console type | telnet |
| First disk | the prepared image, interface `virtio` |
| CD-ROM | none |
| Network adapter | 1, type `virtio-net-pci` |
| Options | `-cpu host` |
| Use as a linked base VM | on |

`-cpu host` is required, because Rocky 9 does not start on the default CPU model of QEMU.

The app finds the template by its ID. Copy the ID from your GNS3 server into `config/template_overrides.local.json`, or let `python install/generate_template_mapping.py` find it. `config/template_overrides.example.json` shows the entry.

## Use RHEL 9 instead

A RHEL 9 image works in the same labs if it has the same packages. Enter the ID of your RHEL 9 template under `rocky9` in `config/template_overrides.local.json`.
