# NT Guided Build: Change Window Checkpoint and Rollback

## Record the state before the change

Save the current neighbors, the OSPF cost and the route to 10.255.2.2 in your notes.

On DIST1:

```
show ip ospf neighbor
show ip ospf interface brief
show ip route 10.255.2.2
```

### What you should see

You have the before values to compare against.

## Configure the archive and change log

Set the archive path and the number of copies, enable configuration logging with syslog notification, and set the logging buffer.

On DIST1:

```
show archive
show running-config | section archive
```

### What you should see

show archive displays the path and a maximum of five copies.

## Take the checkpoint

Run archive config, then note the file name that show archive reports as the most recent one. Use the name from the numbered list. The "next archive file" name contains the literal text <timestamp> and does not exist yet.

On DIST1:

```
archive config
show archive
```

### What you should see

One archive file is listed and you have written down its name.

## Make the planned change

Set the OSPF cost of Gi0/1 to 100. Change nothing else in the window.

On DIST1:

```
show ip ospf interface brief
show archive log config all
```

### What you should see

The new cost is active and the change log shows your commands.

## Check the acceptance criteria

Compare the neighbors and the route with your notes.

On DIST1:

```
show ip ospf neighbor
show ip route 10.255.2.2
```

### What you should see

Two neighbors are FULL and the route uses 10.0.0.5.

## Rehearse the rollback

Pretend that a check failed. Run configure replace with the checkpoint file name, and check that the old cost returns. Type the first command yourself, with your file name in place of <checkpoint-file>. The router asks whether to go on: type y. It takes about a minute, and then you can run the second command.

On DIST1:

```
configure replace flash0:<checkpoint-file> list
```

On DIST1:

```
show ip ospf interface brief
```

### What you should see

The cost of Gi0/1 matches your notes from before the change.

## Close the change

Apply the change again, repeat the acceptance checks, and save the configuration.

On DIST1:

```
show ip route 10.255.2.2
write memory
show logging
```

### What you should see

The accepted change is saved and the log shows the full sequence.
