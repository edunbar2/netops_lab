# Spot configuration drift

This lab has nothing to configure. On `AUTO_WS`, read `/root/ccna/api/device.json` to compare what was planned for the router with what was actually found.

### According to `/root/ccna/api/device.json`, which two values do not match?

- [ ] `managementIp` (`192.168.60.1`) and `platform` (`ios`)
- [x] `desiredHostname` (`R1`) and `observedHostname` (`EDGE1`)
- [ ] `desiredHostname` (`EDGE1`) and `observedHostname` (`R1`)
- [ ] `managementIp` (`192.168.60.1`) and `desiredHostname` (`R1`)

The file lists `"desiredHostname": "R1"` and `"observedHostname": "EDGE1"`. The planned name and the observed name disagree.

### What do network engineers call it when a device’s observed state no longer matches its desired state?

- [ ] Anomaly detection
- [ ] Load balancing
- [ ] Port security
- [x] Configuration drift

Configuration drift happens when real device settings move away from the written plan—often after a manual edit or an outdated document.

### Because the file shows `R1` as desired and `EDGE1` as observed, what should you do before changing the router?

- [ ] Erase the JSON file so the mismatch disappears
- [ ] Turn off the router’s management IP address
- [x] Confirm whether the plan (`R1`) or the device (`EDGE1`) holds the intended hostname
- [ ] Change `platform` from `ios` to something else

Drift only tells you the two sides disagree. Check which side is right first—either rename the device back to `R1`, or update the plan to `EDGE1` if the new name was intended.
