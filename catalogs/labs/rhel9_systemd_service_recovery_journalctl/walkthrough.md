# RHEL9 Guided Build: systemd Service Recovery with journalctl

## Check the service

Look at the unit state and at the last messages.

On RHEL9_SRV:

```
systemctl status LABAPP.service --no-pager
systemctl is-enabled LABAPP.service
```

### What you should see

The service is enabled but failed.

## Find the reason

Filter the journal to this unit and this boot. The application says why it refuses to start.

On RHEL9_SRV:

```
journalctl -u LABAPP.service -b -n 30 --no-pager
ls -ld /run/labapp
```

### What you should see

You can see the missing directory.

## Read the unit

Check what the unit does and does not define. A directory created by hand under /run would be gone after a reboot.

On RHEL9_SRV:

```
systemctl cat LABAPP.service --no-pager
systemctl show LABAPP.service -p Restart -p RuntimeDirectory
```

### What you should see

You see that there is no runtime directory, restart policy or ordering.

## Create the drop-in

Use systemctl edit to add the ordering in the Unit section, and the runtime directory and restart settings in the Service section. The first command opens an editor. Save and close it before you run the second.

On RHEL9_SRV:

```
sudo systemctl edit LABAPP.service
```

On RHEL9_SRV:

```
systemctl cat LABAPP.service --no-pager
```

### What you should see

systemctl cat shows the original unit followed by your override.

## Reload and start

Reload systemd, clear the failed state, and start the service.

On RHEL9_SRV:

```
sudo systemctl daemon-reload
sudo systemctl reset-failed LABAPP.service
sudo systemctl restart LABAPP.service
curl -s http://localhost:8080/
```

### What you should see

The service is running and the page loads.

## Test the recovery

Kill the main process and watch systemd start it again.

On RHEL9_SRV:

```
sudo systemctl kill -s SIGKILL LABAPP.service
sleep 7
systemctl status LABAPP.service --no-pager
systemctl show LABAPP.service -p NRestarts
```

### What you should see

The service is active again and the restart counter has increased.
