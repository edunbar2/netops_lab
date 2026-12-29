# RHEL9 Guided Build: firewalld Zones, Services, and Rich Rules

## Record the starting policy

Find the active zone and its services. Then test ports 22 and 80 from CLIENT and COLLECTOR. A web server already runs on port 80.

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

SSH is open to both hosts and HTTP is blocked for both.

## Create the zone

Create labservers as a permanent zone and reload firewalld, because a new zone is not available until then.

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

labservers is in the list.

## Allow HTTP

Add the http service to the permanent configuration of labservers.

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

Only http is listed.

## Add the rich rules

Add an accept rule for SSH from 10.150.50.100 and a reject rule for HTTP from 10.150.50.50. Firewalld checks reject rules before allow rules of the same priority.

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

Reload firewalld, then set the zone on the NetworkManager profile and bring it up. NetworkManager owns the interface, so set the zone there. Work on the console, not over SSH.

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

The interface is listed under labservers.

## Test from both hosts

Repeat the port tests.

On CLIENT, COLLECTOR:

```
nc -vz -w 3 10.150.50.20 80
nc -vz -w 3 10.150.50.20 22
```

### What you should see

CLIENT reaches both ports and COLLECTOR reaches neither.

## Compare runtime and permanent settings

Reload once more and compare the two outputs.

On RHEL9_SRV:

```
sudo firewall-cmd --reload
sudo firewall-cmd --zone=labservers --list-all
sudo firewall-cmd --permanent --zone=labservers --list-all
```

### What you should see

Services and rich rules are the same in both.
