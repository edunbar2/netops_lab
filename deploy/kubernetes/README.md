# Run the learning site on Kubernetes

`base/` is what every site has in common. Each site, such as one at home and one at work, has a small folder of its own settings, and its own address, data and backups. `example-site/` is one to copy.

The site has no accounts yet. Everyone who can open its address can use and remove every lab, so keep it on a network you trust, or behind a VPN.

## What the cluster needs

- The pod can reach the GNS3 server: its web address, and the console ports (5000 to 10000 by default).
- An ingress controller. The annotations in `base/50-ingress.yaml` are for ingress-nginx. With another one, allow WebSockets.
- A certificate for the site's address, in a secret in the site's namespace.
- A data volume and a backup location. [What the site needs from storage](../../docs/STORAGE.md) describes both.

## Build the image

The image is not published anywhere, so each site builds its own. In the top folder of this repository:

```bash
TAG=$(git rev-parse --short HEAD)
docker build --build-arg BUILD=$TAG -t netops-labs:$TAG .
```

Then bring it to the cluster in one of two ways:

- **Your own registry.** Tag the image with the registry's name, push it, and set `newName` in the site's `kustomization.yaml`. Use a registry that only your own network can reach.
- **By hand.** Save it with `docker save netops-labs:$TAG | gzip > netops-labs.tar.gz`, copy it to every node that may run the site, and run `sudo ctr -n k8s.io images import netops-labs.tar.gz` there. This is for clusters that use containerd.

Use a new tag for every build. With an old tag, the cluster would not notice that the image has changed.

## Set up a site

1. Copy `example-site/` to a private place, together with `base/`. Your copy will hold your addresses.
2. Fill in `site.env`: a short name, the site's address and the GNS3 server.
3. Describe the backup location in `backup-volume.yaml`.
4. In `kustomization.yaml`, set the namespace, version, storage class and certificate secret.
5. Create the namespace and the secrets if they are not there yet. Then, in your site's folder:

   ```bash
   kubectl diff -k .
   kubectl apply -k .
   kubectl -n netops-labs rollout status deployment/netops-labs
   ```

`https://<your address>/health` answers `{"status":"ok"}` when the site runs. It does not check the GNS3 server.

Two sites on one cluster need two namespaces, and two names for the backup volume. Two sites can share a GNS3 server and a backup location, because each puts its own name on its labs and copies.

## Update a site

Build the new image and bring it to the cluster. Then change `newTag` in `kustomization.yaml` and apply again. The site backs up its database first, and is away for a few seconds. Open consoles come back after a page reload, and labs keep running on the GNS3 server.

A restart closes open consoles. Before an update, `https://<your address>/api/status` tells whether that would disturb somebody:

| Field | Meaning |
| --- | --- |
| `build` | The commit that the running image was built from |
| `activity.labs_building` | Labs that are starting now. A restart would make them fail |
| `activity.open_consoles` | Consoles that a browser shows now, also in a forgotten tab |
| `activity.last_active` | When somebody last started, changed or finished a lab, or typed in a console. `null` if nobody has since the site started |

If the new version doesn't work, put the old tag back. An older version can't read a database that a newer one has changed. In that case, also [restore the backup from before the update](../../docs/STORAGE.md#restore).

## Remove a site

`kubectl delete -k .` also deletes the data volume's claim. With many storage classes, `local-path` for example, that deletes the data for good. Make a backup first.
