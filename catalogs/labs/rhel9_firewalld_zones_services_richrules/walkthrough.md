# RHEL9 Guided Build: firewalld Zones, Services, and Rich Rules

## Record the starting policy

Find the active zone and its rules on `RHEL9_SRV` (`10.150.50.20`). `--list-all` with no `--zone=` shows the default zone, `public`. Then run both `nc` port tests on `CLIENT` and again on `COLLECTOR` (`-v` verbose, `-z` test the port without sending data, `-w 3` wait at most 3 seconds). A web server already runs on port `80`.

On RHEL9_SRV:

```
sudo firewall-cmd --get-active-zones
sudo firewall-cmd --list-all
```

On CLIENT, COLLECTOR:

```
nc -vz -w 3 10.150.50.20 80
nc -vz -w 3 10.150.50.20 22
```

### What you should see

SSH (port `22`) connects from both hosts, and HTTP (port `80`) is blocked for both, because `public` allows `ssh` and not `http`.

## Create the zone

Create `labservers` as a permanent zone on `RHEL9_SRV` and reload `firewalld`, because a new zone is not usable in memory until then. Check with `sudo firewall-cmd --get-zones`.

On RHEL9_SRV:

```
sudo firewall-cmd --get-zones
```

### Commands to enter

A permanent change is only written to disk, and the reload makes it active.

On RHEL9_SRV:

```
sudo firewall-cmd --permanent --new-zone=labservers
sudo firewall-cmd --reload
```

### What you should see

`labservers` appears in `--get-zones` (all defined zones). It does not appear in `--get-active-zones` yet because no interface or source address is assigned to it.

## Allow HTTP

Add the `http` service to the permanent configuration of `labservers`. Pass `--permanent` to `--list-services` too, because you haven’t reloaded yet — without `--permanent`, `firewall-cmd` reads the empty runtime zone.

On RHEL9_SRV:

```
sudo firewall-cmd --permanent --zone=labservers --list-services
```

### Commands to enter

A service is a name for its ports, here TCP port 80.

On RHEL9_SRV:

```
sudo firewall-cmd --permanent --zone=labservers --add-service=http
```

### What you should see

Only `http` is listed (not even `ssh`, because a new custom zone starts empty).

## Add the rich rules

Because `labservers` starts empty, add a rich rule accepting SSH from `CLIENT` (`10.150.50.100/32`), then add a rich rule rejecting HTTP from `COLLECTOR` (`10.150.50.50/32`). Keep the single quotes around each rule and the double quotes inside it. `/32` matches that single IP address. At the same priority (the default `0`), `firewalld` evaluates `reject` rules before `accept` rules and zone services, so the reject rule overrides the `http` service for `COLLECTOR` alone.

On RHEL9_SRV:

```
sudo firewall-cmd --permanent --zone=labservers --list-rich-rules
```

### Commands to enter

A rich rule can allow or reject by who is asking.

On RHEL9_SRV:

```
sudo firewall-cmd --permanent --zone=labservers --add-rich-rule='rule family="ipv4" source address="10.150.50.100/32" service name="ssh" accept'
sudo firewall-cmd --permanent --zone=labservers --add-rich-rule='rule family="ipv4" source address="10.150.50.50/32" service name="http" reject'
```

### What you should see

Both rules are listed with the right source and service.

## Move the connection

Reload `firewalld` so the `http` service and both rich rules are active in memory, then set `labservers` on the NetworkManager profile `LAB-RHEL9_SRV` and bring it up. NetworkManager owns the interface on RHEL 9, so assign the zone on the profile (`nmcli -f connection.zone` prints only that field). Work on `RHEL9_SRV`’s console, not over SSH, because restarting the connection or switching the zone can drop your SSH session.

On RHEL9_SRV:

```
nmcli -f connection.zone connection show LAB-RHEL9_SRV
sudo firewall-cmd --get-active-zones
```

### Commands to enter

The zone takes effect for the interface when the profile comes up again.

On RHEL9_SRV:

```
sudo firewall-cmd --reload
sudo nmcli connection modify LAB-RHEL9_SRV connection.zone labservers
sudo nmcli connection up LAB-RHEL9_SRV
```

### What you should see

`nmcli` prints `labservers`, and `sudo firewall-cmd --get-active-zones` lists `labservers` with the server’s interface underneath it.

## Test from both hosts

Repeat the same `nc` port tests from `CLIENT` (`10.150.50.100`) and `COLLECTOR` (`10.150.50.50`) against `RHEL9_SRV` (`10.150.50.20`).

On CLIENT, COLLECTOR:

```
nc -vz -w 3 10.150.50.20 80
nc -vz -w 3 10.150.50.20 22
```

### What you should see

`CLIENT` reaches both port `80` (`http` service) and port `22` (SSH rich rule). `COLLECTOR` reaches neither: port `80` is blocked by the HTTP reject rule, and port `22` is blocked because `labservers` has no general `ssh` service.

## Compare runtime and permanent settings

Reload `firewalld` once more and compare the runtime and permanent outputs to confirm the policy comes from disk and nothing depended on a runtime-only change.

On RHEL9_SRV:

```
sudo firewall-cmd --reload
sudo firewall-cmd --zone=labservers --list-all
sudo firewall-cmd --permanent --zone=labservers --list-all
```

### What you should see

Services (`http`) and both rich rules match in both outputs. (It is normal if `interfaces:` appears only in the runtime output, because NetworkManager holds the interface-to-zone binding.)
