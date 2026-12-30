# RHEL9 Guided Build: Podman Container Service with systemd Autostart

## Inspect the running container

Record the image, port, volume and memory limit, because the service must keep them. `podman ps` shows the image and published port (`8080:8080`), while `podman inspect` prints the memory limit in bytes (`268435456` for 256 MB) and the bind mount (`/srv/labapp:/var/www/html:Z`, where `:Z` labels the folder for SELinux so the container can read it). `curl -s` fetches the page silently.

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

In `/etc/systemd/system`, run `podman generate systemd` with `--new`, `--files` and `--name LABAPP`, then return to your home directory (`cd`). The deprecation warning is expected: Podman recommends Quadlet for new setups, but `podman generate systemd` still works on RHEL 9 and Rocky 9.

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

Remove the manual container first, because the name and the port are in use. Then reload systemd so it reads the new unit file, and enable and start the service.

On RHEL9_SRV:

```
sudo podman ps
```

### Commands to enter

`-f` stops and removes the running container in one step, `daemon-reload` loads the new unit file, and `--now` both enables the service at boot and starts it right away.

On RHEL9_SRV:

```
sudo podman rm -f LABAPP
sudo systemctl daemon-reload
sudo systemctl enable --now container-LABAPP.service
```

### What you should see

The service is active and `podman ps` shows a new `LABAPP` container.

## Check the application

Load the page and read the logs from both sides: `podman logs` shows output from the web server inside the container, while `journalctl` shows systemd starting and managing the service (`-u` picks one unit, `-n 20` shows the last 20 lines).

On RHEL9_SRV:

```
curl -s http://localhost:8080/
sudo podman logs LABAPP
journalctl -u container-LABAPP.service -n 20 --no-pager
```

### What you should see

The page returns `"container lab page"` and both logs show the start.

## Test the recovery

Kill the container, wait, and check it. Because the generated unit defaults to `Restart=on-failure` and `podman kill` stops the container abruptly, systemd starts a fresh container automatically. Then restart the service, and reboot if you have time.

On RHEL9_SRV:

```
sudo podman kill LABAPP
sleep 5
sudo podman ps
sudo systemctl restart container-LABAPP.service
systemctl is-enabled container-LABAPP.service
```

### What you should see

`podman ps` shows a fresh `LABAPP` container each time without a manual `podman` command, and `is-enabled` reports `enabled`.
