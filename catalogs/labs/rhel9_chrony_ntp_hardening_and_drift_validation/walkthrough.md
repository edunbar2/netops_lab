# RHEL9 Guided Build: chrony NTP Hardening and Drift Validation

## Check the starting state

See whether chronyd runs and which sources are configured.

On RHEL9_SRV:

```
systemctl status chronyd --no-pager
grep -E '^(server|pool)' /etc/chrony.conf
timedatectl status
```

### What you should see

chronyd is inactive and you have found the unapproved source.

## Test the approved source

Make sure that GW1 answers before you depend on it.

On RHEL9_SRV:

```
ping -c 3 10.150.50.1
```

### What you should see

GW1 answers.

## Edit the configuration

Remove all server and pool lines from /etc/chrony.conf and add GW1 with iburst. Leave the other settings as they are.

On RHEL9_SRV:

```
grep -E '^(server|pool)' /etc/chrony.conf
```

### Commands to enter

The first command deletes every source line, and the second adds the only approved one.

On RHEL9_SRV:

```
sudo sed -i -E '/^(pool|server) /d' /etc/chrony.conf
echo 'server 10.150.50.1 iburst' | sudo tee -a /etc/chrony.conf
```

### What you should see

Exactly one source line is left.

## Enable and start the service

Enable chronyd at boot and start it in one step.

On RHEL9_SRV:

```
sudo systemctl enable --now chronyd
systemctl is-enabled chronyd
systemctl is-active chronyd
<!-- wait 60 -->
```

### What you should see

The service is enabled and active.

## Verify the synchronization

Give it up to a minute. In the sources list, ^? means not yet reachable and ^* means selected.

On RHEL9_SRV:

```
chronyc sources -v
chronyc tracking
```

### What you should see

GW1 (10.150.50.1) is marked ^* and the leap status is normal. The list can show GW1 by its name, gw1.lab.local.

## Test a restart

Restart the service, and reboot if you have time. Wait up to a minute, then check the source again (`chronyc sources`) and the clock status (`timedatectl status`).

On RHEL9_SRV:

```
sudo systemctl restart chronyd
<!-- wait 60 -->
```

On RHEL9_SRV:

```
chronyc sources
timedatectl status
```

### What you should see

The server synchronizes again without any manual step.
