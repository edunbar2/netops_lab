# How systemd runs services

Reading time: 3 minutes

When a Red Hat Enterprise Linux (RHEL) 9 server boots, the Linux kernel starts one master program first: **`systemd`**, running as **PID 1** (process ID 1). From that moment until shutdown, `systemd` manages every background **service** on the server, such as web servers, databases, and SSH, along with other **units** (managed resources) like scheduled timers, mounted filesystems, and boot milestones called targets.

Think of `systemd` like a theater’s stage manager. The stage manager keeps every backstage crew member working on cue, tracks who is on stage right now versus who is on tomorrow’s call sheet, reads sticky-note script edits without marking up the printed script, and keeps a single show logbook.

That distinction between “right now” and “at boot” catches almost everyone at first. For any service, `systemd` tracks two separate states:

- **Active, inactive, or failed:** what the service is doing right now. An **active** service is running, an **inactive** service is stopped, and a **failed** service crashed or exited with an error.
- **Enabled or disabled:** whether `systemd` starts the service automatically at boot. A service can be active right now yet disabled at boot, or enabled for boot yet currently stopped or failed.

To know how to start and stop each program, `systemd` reads **unit files**. RHEL 9 separates those files by who owns them:

- **`/usr/lib/systemd/system/`** holds vendor unit files installed by RPM software packages (the printed master script). Never edit files here directly, because a future package update can overwrite your edits.
- **`/etc/systemd/system/`** holds administrator files and **drop-in files** (the stage manager’s sticky notes). Placing a small `.conf` override inside `/etc/systemd/system/<unit>.d/` lets you adjust settings like restart policies, runtime directories, or startup order while leaving the vendor file untouched across updates.

```networks
title: How systemd layers unit files and tracks a service
Vendor defaults | /usr/lib/systemd/system/ | Package unit file | Overwritten by updates
Admin drop-in | /etc/systemd/system/httpd.service.d/ | override.conf | Kept across updates
Live systemd state | Loaded by daemon-reload | Active, inactive, or failed now | Enabled or disabled at boot
caption: Put custom settings in drop-in files, reload unit definitions into memory, and restart the service.
```

Because `systemd` caches unit definitions in memory, saving a drop-in file on disk does not take effect by itself. First you tell `systemd` to re-read unit definitions with **`daemon-reload`**, and then you restart the service so the running process picks up the updated rules.

When a service enters the failed state, resist the urge to guess. `systemd` gathers output and error messages from every service into a centralized journal. Reading a unit’s entries with **`journalctl`** opens the stage manager’s logbook right to the page that explains why the service stopped.

## Words to know

- **PID 1 (`systemd`):** the first process Linux starts at boot, managing services and other system units.
- **Unit:** a resource `systemd` manages, such as a `.service`, `.timer`, `.mount`, or `.target`.
- **Active vs. enabled:** active means running right now; enabled means set to start automatically at boot.
- **Drop-in file:** a small `.conf` override under `/etc/systemd/system/<unit>.d/` that customizes a unit without editing vendor files.
- **`daemon-reload`:** the action that tells `systemd` to re-read changed unit and drop-in files from disk.
- **`journalctl`:** the tool used to read centralized logs collected by `systemd` for the system or a specific unit.

## Check yourself

### What is the difference between a service being active and being enabled?

- [ ] Active means installed from a package, while enabled means customized with a drop-in
- [x] Active means running right now, while enabled means configured to start automatically at boot
- [ ] Active means logging to the journal, while enabled means listening on a network port

Systemd tracks current runtime state and boot behavior separately. A service can be active right now without being enabled for the next reboot, or enabled for boot while currently stopped or failed.

### Why should you put custom service settings in a drop-in file under /etc/systemd/system instead of editing the vendor file in /usr/lib/systemd/system?

- [ ] Systemd ignores files stored in /usr/lib/systemd/system during boot
- [ ] Drop-in files automatically restart services without any reload step
- [x] Package updates can overwrite vendor files in /usr/lib/systemd/system, while drop-in files survive updates

Vendor files belong to the installed RPM package and may be replaced during updates. Drop-in files in /etc/systemd/system layer your changes on top safely.

### You manually create a new drop-in file on disk to change a running service’s restart policy. What must you do so the running service uses the new setting?

- [x] Reload systemd’s unit definitions with daemon-reload, then restart the service
- [ ] Disable and re-enable the service without restarting it
- [ ] Reboot the server, because systemd only reads drop-in files once at boot

Systemd caches unit definitions in memory. Running daemon-reload loads the updated drop-in from disk, and restarting the service applies the new policy to the running process.

### A service switches to the failed state right after starting. Where should you look first to see why it exited?

- [ ] Inside the vendor unit file under /usr/lib/systemd/system
- [x] In the service’s centralized log entries using journalctl
- [ ] In the list of enabled boot targets

Systemd captures startup output and failure messages from each unit in its centralized journal, so checking the service with journalctl shows the exact error it logged before stopping.
