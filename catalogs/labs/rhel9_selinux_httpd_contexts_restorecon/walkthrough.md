# RHEL9 Guided Build: SELinux HTTPD Context Recovery with restorecon

## See the failure

Request the page. Then check the normal suspects: the service and the file permissions.

On RHEL9_SRV:

```
curl -sI http://localhost/index.html
systemctl is-active httpd
ls -l /srv/labsite
```

### What you should see

The answer is 403 although httpd runs and the file is readable for everyone.

## Find the denial

Search the audit log. Note the source type, the target type and the file.

On RHEL9_SRV:

```
getenforce
sudo ausearch -m AVC -ts recent
```

### What you should see

You see httpd_t denied on a file with type user_home_t.

## Compare the labels

Compare your path with the standard web directory, and ask the policy what your path should have.

On RHEL9_SRV:

```
ls -Zd /srv/labsite /var/www/html
matchpathcon /srv/labsite/index.html
```

### What you should see

The policy has no web type for /srv/labsite, so restorecon alone cannot fix it.

## Add the persistent rule

Use semanage fcontext with the type httpd_sys_content_t and a pattern that covers the directory and everything in it.

On RHEL9_SRV:

```
sudo semanage fcontext -l -C
```

### Commands to enter

The rule tells SELinux what the label of this path should be, so that a later relabel keeps it.

On RHEL9_SRV:

```
sudo semanage fcontext -a -t httpd_sys_content_t '/srv/labsite(/.*)?'
```

### What you should see

Your rule is listed as a local customization.

## Relabel the path

Apply the rule with a recursive, verbose restorecon.

On RHEL9_SRV:

```
sudo restorecon -Rv /srv/labsite
ls -Z /srv/labsite
```

### What you should see

The files have the type httpd_sys_content_t.

## Verify the page and the policy

Load the page, run restorecon again, and look for new denials.

On RHEL9_SRV:

```
curl -s http://localhost/index.html
sudo restorecon -Rv /srv/labsite
sudo ausearch -m AVC -ts recent
```

### What you should see

The page loads and the second relabel prints nothing. The search can still list the old denials from before your fix. Compare their times: none is newer.
