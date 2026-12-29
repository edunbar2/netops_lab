# “This router doesn’t match its documentation”

## Read the device data

This lab only reads and compares data on `AUTO_WS`. It does not log into or change `R1`. Print `/root/ccna/api/device.json` to compare what was planned with what was found.

On AUTO_WS:

```
cat /root/ccna/api/device.json
```

### How it works

(`cat` is explained in “The log server shows nothing from this router”, and JSON objects and name/value pairs are explained in “How programs talk to network devices”.)

- In Infrastructure as Code (IaC), you keep a written plan of how devices should be configured. That plan is the **desired state**.
- What a device is actually set to right now is the **observed state**.
- When observed state no longer matches desired state, that gap is called **configuration drift**. Drift often happens after someone makes a quick manual change on a device or forgets to update the plan.

### What you should see

```text
{
  "desiredHostname": "R1",
  "observedHostname": "EDGE1",
  "managementIp": "192.168.60.1",
  "platform": "ios"
}
```

- `desiredHostname` is `"R1"`—what the plan expects.
- `observedHostname` is `"EDGE1"`—what was actually seen on the device.
- Those two values do not match, so the hostname has drifted.

### Why this matters

Spotting drift tells you the plan and the real device disagree. Before changing anything on a real network, check with your team which one is right: rename the device back to `R1`, or update the desired-state file to `EDGE1` if the change was meant to stay.
