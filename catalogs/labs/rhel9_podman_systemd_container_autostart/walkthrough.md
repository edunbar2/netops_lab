# RHEL9 Guided Build: Podman Container Service with systemd Autostart

## Inspect the running container

Record the image, port, volume and memory limit, because the service must keep them.

On RHEL9_SRV:

```
sudo podman ps
sudo podman inspect LABAPP --format '{{.HostConfig.Memory}} {{.HostConfig.Binds}}'
curl -s http://localhost:8080/
```

### What you should see

The page loads and you have the settings in your notes.

## See what is missing

Look for a unit that manages the container.

On RHEL9_SRV:

```
systemctl list-unit-files 'container-*' --no-pager
```

### What you should see

No unit exists, so nothing starts the container at boot.

## Generate the unit

In /etc/systemd/system, run podman generate systemd with --new, --files and --name LABAPP. The deprecation warning is expected.

On RHEL9_SRV:

```
cat /etc/systemd/system/container-LABAPP.service
```

### Commands to enter

With --new, the unit creates a fresh container at each start. --files writes it into the current directory.

On RHEL9_SRV:

```
cd /etc/systemd/system
sudo podman generate systemd --new --files --name LABAPP
cd
```

### What you should see

The unit contains a podman run line with your port, volume and memory limit.

## Hand the container over to systemd

Remove the manual container first, because the name and the port are in use. Then reload systemd, and enable and start the service.

On RHEL9_SRV:

```
sudo podman rm -f LABAPP
sudo systemctl daemon-reload
sudo systemctl enable --now container-LABAPP.service
sudo podman ps
```

### What you should see

The service is active and podman ps shows a new LABAPP container.

## Check the application

Load the page and read the logs from both sides.

On RHEL9_SRV:

```
curl -s http://localhost:8080/
sudo podman logs LABAPP
journalctl -u container-LABAPP.service -n 20 --no-pager
```

### What you should see

The page loads and both logs show the start.

## Test the recovery

Kill the container, wait, and check it. Then restart the service, and reboot if you have time.

On RHEL9_SRV:

```
sudo podman kill LABAPP
sleep 5
sudo podman ps
sudo systemctl restart container-LABAPP.service
systemctl is-enabled container-LABAPP.service
```

### What you should see

The container returns each time without a manual podman command.
