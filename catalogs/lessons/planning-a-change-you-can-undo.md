# Planning a change you can undo

Reading time: 3 minutes

Even senior engineers make typos. What separates a calm maintenance window from an outage is having a reliable way back. Think of a network change like a rock climber moving up a cliff: before reaching for a new hold, you start on solid ground, inspect the route, clip into a safety anchor, and test your grip before unclipping.

Solid ground is a **golden baseline**: a documented, hardened starting configuration shared across devices of the same role. It standardizes management access, security settings, logging, and time, so you modify a predictable system instead of guessing what hidden commands sit on the box.

Before entering configuration mode, run **pre-change checks**. Record interface states, routing tables, neighbor sessions, and key reachability tests. If a branch link is down afterward, those notes prove whether your edit broke it or it was already failing.

Keep the device’s two configuration files straight:

- **Running-config:** the active configuration in RAM controlling traffic right now.
- **Startup-config:** the saved file in non-volatile storage (memory that keeps data without power) loaded after a reboot.

Never overwrite startup-config before verifying your change. Enable a **configuration archive** and save a **checkpoint**, a clean snapshot of the current running-config. An archive lets you compare exact line-by-line differences and restore the prior state cleanly.

When working remotely over SSH, one wrong access list or mask can lock you out instantly. Before risky edits, clip into a **rollback timer**. On Cisco IOS, a timed revert session (`configure terminal revert timer 5` for a five-minute window—with the configuration archive set up first—or `configure replace` with a timer) watches the clock while you edit. If you lose access and cannot run `configure confirm` in time, the device automatically restores the checkpoint to running-config without rebooting or dropping unaffected traffic. On devices without archive rollback, scheduling a timed reboot (`reload in`) is the fallback: a lockout triggers a reboot back to the untouched startup-config, while a verified change is kept with `reload cancel`.

```networks
title: Safe change workflow on a remote router
1. Prepare | Golden baseline | Run pre-change checks | Save archive checkpoint
2. Protect | Start rollback timer | Edit running-config | Keep startup-config untouched
3. Verify | Re-run checks | Confirm change | Save (write memory)
caption: Every step records what changed and provides an automatic path back if access drops.
```

After editing, re-run your exact pre-change checks and compare the results line by line. If you configured conditional failover (such as a route tied to an IP SLA probe), test that traffic actually shifts to the backup path when the primary link fails. Only once everything matches your plan do you confirm the change, cancel the timer, and save running-config to startup-config (with `write memory` or `copy running-config startup-config`).

## Words to know

- **Golden baseline:** a standard, hardened starting configuration for devices of a given role.
- **Pre-change check:** operational output saved before an edit for before-and-after comparison.
- **Running-config:** the live configuration in RAM that takes effect immediately.
- **Startup-config:** the saved configuration loaded when a device powers on or reboots.
- **Configuration archive:** a stored history of config snapshots supporting diffs and clean rollbacks.
- **Rollback timer:** a countdown that automatically reverts changes unless you confirm them in time.

## Check yourself

### Why should you wait to save running-config to startup-config until after verification?

- [ ] Routers refuse to apply commands until startup-config is updated
- [x] Leaving startup-config untouched preserves a known good fallback if you get locked out
- [ ] Saving early deletes the configuration archive automatically

Keeping the startup-config unchanged during testing ensures that a scheduled reload still brings the device back to its last working state.

### What is the main advantage of a configuration revert timer over a scheduled reload?

- [x] It rolls back the running-config automatically without rebooting the device
- [ ] It automatically saves new edits to startup-config every minute
- [ ] It disables SSH so nobody else can log in during the change

A configuration revert timer restores the previous checkpoint directly to the running-config, avoiding the full outage caused by rebooting a router or switch.

### Why do engineers capture pre-change checks before making any edits?

- [ ] Because switches require a ping test before entering configuration mode
- [ ] To clear old entries out of the routing table
- [x] To establish a baseline of normal state so they can tell what their change actually affected

Comparing post-change output against pre-change checks proves whether a failure was introduced by the change or already existed beforehand.

### You started a five-minute configuration revert timer, applied your edit, and verified that all checks pass. What should you do next?

- [ ] Wait for the five-minute timer to expire so the change becomes permanent
- [x] Confirm the change to cancel the revert timer, then save running-config to startup-config
- [ ] Reboot the device immediately before confirming the change

If you let the timer expire, the device undoes your work. Confirming the change cancels the rollback, and saving writes the verified state to startup-config.
