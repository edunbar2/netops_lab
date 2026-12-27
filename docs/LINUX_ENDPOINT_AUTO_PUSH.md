# Linux Endpoint Auto-Push

1.1.0 adds automatic Linux endpoint setup for supported Alpine, RHEL9 and Rocky 9 templates. The RHEL9 Operations labs choose Rocky 9 for their server themselves, so it is not a host type.

## Supported host types

```text
alpine
rhel9
```

VPCS endpoint auto-push is still supported.

## How it works

The generator renders the endpoint setup template, opens the node console, attempts to reach a Linux shell, and types the generated setup commands. It waits for the prompt after each command before it types the next one. A command that does not finish within two minutes stops the setup of that endpoint and is reported.

The same setup content is always written to:

```text
endpoint_setup/
```

Push logs are written to:

```text
endpoint_push_logs/
```

## CLI examples

Alpine:

```bash
python3 -m netops_labs \
  --server http://gns3.example.local \
  --scenario skill_encor_eigrp_advanced \
  --host-type alpine \
  --push-config \
  --push-endpoints \
  --linux-endpoint-username root \
  --linux-endpoint-password ''
```

RHEL9:

```bash
python3 -m netops_labs \
  --server http://gns3.example.local \
  --scenario skill_encor_eigrp_advanced \
  --host-type rhel9 \
  --push-config \
  --push-endpoints \
  --linux-endpoint-username cloud-user \
  --linux-endpoint-password '<password-if-required>'
```

Without a password, RHEL9 nodes use `default_username` and `default_password` of the `rhel9` template, and Rocky 9 nodes those of `rocky9`. The setup script needs `sudo`, so the app enters the same password for it once.

## GUI usage

The GUI includes:

```text
Push supported endpoints
Linux endpoint user
Linux endpoint password
```

Enable endpoint push, select `alpine` or `rhel9` as the host type, and provide credentials if the image requires them.

## Verification commands on Linux endpoints

After endpoint push, open the endpoint console and run:

```bash
ip addr show eth0
ip route
ping -c 4 <gateway>
```

For example:

```bash
ip addr show eth0
ip route
ping -c 4 10.180.10.1
```

## Troubleshooting

If the login fails, the script is not run, and the problem is printed and saved in `push_problems.md`. If endpoint push does not complete:

1. Open the endpoint console and confirm it reaches a login prompt or shell.
2. Confirm the username and password.
3. Check `endpoint_push_logs/<node>_endpoint_push.log`.
4. Apply the generated file from `endpoint_setup/` manually if the image uses a non-standard login workflow.

Linux endpoint console behavior can vary by image. The generated setup files remain the source of truth even if automatic push is not successful.
