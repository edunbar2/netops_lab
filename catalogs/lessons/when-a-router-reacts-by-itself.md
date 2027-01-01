# When a router reacts by itself

Reading time: 3 minutes

A modern office building does not wait for a technician to drive across town when a smoke detector trips. An on-site alarm panel senses the trigger immediately and runs a numbered checklist on its own: sound the horn, close fire doors, and call the lobby desk. **Cisco Embedded Event Manager (EEM)** puts that same self-reliant automation panel right inside a router or switch.

Because EEM runs locally on the device itself, it reacts in seconds and keeps working even if the wide-area network (WAN) link to your central monitoring server just failed. Most engineers build EEM policies as an **EEM applet**, a short configuration block made of two parts: an **event** to watch for and a numbered list of **actions** to execute when that event happens.

Built-in **event detectors** continuously monitor the device for triggers, including:

- **Syslog patterns:** firing whenever the router logs a matching message, such as an interface changing state.
- **Interface counters:** reacting when errors, drops, or load cross a threshold.
- **Timers and schedules:** running checks every few minutes or at set times of day.
- **CLI events:** catching or blocking specific commands typed by an administrator.

When the detector matches, the applet executes its actions in the order of their labels, such as `1.0`, `2.0`, and `3.0`. The labels are sorted as text, not as numbers, so `10.0` runs before `2.0`. Actions can run CLI commands, write custom syslog alerts (device log messages), send SNMP traps (alerts to a monitoring server), or save diagnostic output before a transient problem disappears.

```networks
title: Inside an EEM applet on a router
Device event | Interface drops or timer fires | Happens locally on the router
Event detector | Matches configured syslog pattern | Wakes up the registered applet
Action sequence | 1.0 enable -> 2.0 CLI command -> 3.0 syslog alert | Runs step by step
caption: EEM watches local triggers and runs ordered actions without external tools.
```

Two practical details trip people up the most when writing EEM applets:

- **The pattern must match the real log message.** A syslog detector compares incoming log lines against your configured pattern (treated as a regular expression). If the pattern contains a typo, names the wrong interface, or fails to match the actual syslog code the router emits (such as `LINEPROTO-5-UPDOWN` or `LINK-3-UPDOWN`), the applet stays registered and never runs.
- **CLI actions start in basic user mode.** Just like a human opening a fresh login, an applet’s background CLI session begins in user EXEC mode (`>`), where privileged commands and configuration changes are blocked. Unless your first CLI action sends `enable` to step into privileged EXEC mode, the diagnostic or recovery commands that follow will fail.

## Words to know

- **Embedded Event Manager (EEM):** an on-device Cisco IOS feature that detects local events and runs automated responses.
- **EEM applet:** a configuration-based EEM policy pairing an event trigger with ordered actions.
- **Event detector:** the component that watches for a specific trigger, such as a syslog message, counter threshold, or timer.
- **Syslog pattern:** the text or regular expression an EEM syslog detector checks against log messages.
- **Action sequence:** the labeled steps, such as 1.0 and 2.0, that an applet executes in order after triggering.

## Check yourself

### Why is an EEM applet helpful when a remote branch loses its WAN link to the central operations center?

- [x] It runs locally on the router itself, so it can collect diagnostics or react without reaching a central server
- [ ] It automatically builds a backup cellular connection without configuration
- [ ] It replaces routing protocols like OSPF and BGP during outages

EEM lives inside the device’s own operating system, allowing immediate local reactions even when central management tools are unreachable.

### How does an EEM syslog event detector compare incoming log lines against its configured pattern?

- [ ] It translates the pattern into an SNMP query sent to an external collector
- [x] It evaluates the configured pattern as a regular expression against incoming syslog messages
- [ ] It compares only the numeric severity level and ignores the message text

An EEM syslog detector checks each local log line using the configured pattern as a regular expression, waking the applet whenever a message matches.

### Which two parts make up a Cisco EEM applet configuration?

- [ ] A central syslog server IP and a NETCONF candidate datastore
- [ ] An external polling schedule and an SSH key pair
- [x] An event to watch for and a labeled list of actions to run when it triggers

An EEM applet pairs a local trigger monitored by an event detector with an ordered sequence of actions, such as CLI commands, syslog messages, or SNMP traps.

### How does an EEM applet determine the order in which to execute its actions?

- [ ] It runs all syslog actions first and all CLI actions last
- [x] It sorts the action labels as text and runs them in that order
- [ ] It runs whichever action takes the least CPU time first

EEM sorts the labels character by character, so 10.0 comes before 2.0. Engineers pick labels that sort the way they should run.
