# RHEL9 Guided Build: Podman Container Service with systemd Autostart

## Inspect the running container

Record the image, published port, bind mount, and memory limit of `LABAPP`, because the `systemd` service must keep them all. `LABAPP` runs as root (a rootful container), so all `podman` commands here use `sudo`. `curl -s` fetches the page silently.

On RHEL9_SRV:

```
sudo podman ps
sudo podman inspect LABAPP --format '{{.HostConfig.Memory}} {{.HostConfig.Binds}}'
curl -s http://localhost:8080/
```

### How it works

- `podman ps` shows the container’s image and published port (`8080:8080`).
- `podman inspect --format '{{.HostConfig.Memory}} {{.HostConfig.Binds}}'` pulls just the memory limit (in bytes: `268435456` is 256 MB) and bind mount out of the full JSON details.
- `:Z` at the end of `/srv/labapp:/var/www/html:Z` tells Podman to label `/srv/labapp` for SELinux so the container can read it.

### What you should see

The page returns `container lab page`, and you have the image, port, memory limit, and bind mount in your notes.

## See what is missing

Check whether any `systemd` unit file already manages `LABAPP`. The quotes around `'container-*'` stop the shell from expanding `*`, and `--no-pager` prints straight to your terminal.

On RHEL9_SRV:

```
systemctl list-unit-files 'container-*' --no-pager
```

### What you should see

No `container-LABAPP.service` unit exists, so nothing restarts `LABAPP` after a reboot or crash.

## Generate the unit

Change into `/etc/systemd/system`, generate a `systemd` unit file from the running `LABAPP` container, and return to your home directory (`cd`). The deprecation warning is expected: Podman recommends Quadlet for new setups, but `podman generate systemd` still works on RHEL 9 and Rocky 9. Then inspect the generated file with `cat`.

On RHEL9_SRV:

```
cat /etc/systemd/system/container-LABAPP.service
```

### How it works

- `--new` tells the unit to create a fresh container at each start (and remove it on stop) instead of tying itself to one container ID.
- `--files` writes `container-LABAPP.service` into the current directory (`/etc/systemd/system`).
- `--name LABAPP` refers to the container by name instead of its random ID.
- `cd` returns you to your home directory so later files are not saved in `/etc/systemd/system` by mistake.

### Commands to enter

Generate the unit inside `/etc/systemd/system`, then step back to your home directory.

On RHEL9_SRV:

```
cd /etc/systemd/system
sudo podman generate systemd --new --files --name LABAPP
cd
```

### What you should see

The unit file exists and contains a `podman run` line keeping your port (`8080:8080`), bind mount (`/srv/labapp:/var/www/html:Z`), memory limit (`256m`), and image.

## Hand the container over to systemd

Remove the manually started `LABAPP` container first, because `systemd` cannot start a second container with the same name or bind port `8080`. Then reload `systemd` so it reads the new unit file, and enable and start the service. Check with `sudo podman ps`.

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

The service starts and stays active, and `sudo podman ps` shows a newly created `LABAPP` container with a fresh container ID.

## Check the application

A new container needs a few seconds before the web server answers, so wait about 15 seconds after it starts before you load the page. Then load the page and read the logs from both sides: `podman logs` shows output from the web server inside the container, while `journalctl` shows systemd starting and managing the service (`-u` picks one unit, `-n 20` shows the last 20 lines).

On RHEL9_SRV:

```
<!-- wait 15 -->
curl -s http://localhost:8080/
sudo podman logs LABAPP
journalctl -u container-LABAPP.service -n 20 --no-pager
```

### What you should see

The page returns `container lab page`, `podman logs` shows the web server startup output, and `journalctl` shows `systemd` starting `container-LABAPP.service`.

## Test the recovery

Kill the container to simulate a crash, pause 5 seconds, and check whether `systemd` replaced it. Then run `systemctl restart` to test a normal admin-initiated restart, and confirm the unit is enabled for boot. Reboot `RHEL9_SRV` afterward if you have time.

On RHEL9_SRV:

```
sudo podman kill LABAPP
sleep 5
sudo podman ps
sudo systemctl restart container-LABAPP.service
systemctl is-enabled container-LABAPP.service
```

### How it works

The generated unit defaults to `Restart=on-failure`. Because `sudo podman kill LABAPP` terminates the container abruptly, `systemd` treats it as a failure and starts a fresh `LABAPP` container automatically.

### What you should see

`sudo podman ps` shows a fresh `LABAPP` container after the kill, without any manual `podman run` command. The restart finishes without an error, and `systemctl is-enabled` reports `enabled`.
