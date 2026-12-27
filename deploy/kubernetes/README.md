# Run the learning site on Kubernetes

`base/` is what every site has in common. Each site, such as one at home and one at work, has a small folder of its own settings, and its own address, data and backups. `example-site/` is one to copy.

The site has no accounts yet. Everyone who can open its address can use and remove every lab, so keep it on a network you trust, or behind a VPN.

## What the cluster needs

- The pod can reach the GNS3 server: its web address, and the console ports (5000 to 10000 by default).
- An ingress controller. The annotations in `base/50-ingress.yaml` are for ingress-nginx. With another one, allow WebSockets.
- A certificate for the site's address, in a secret in the site's namespace.
- A data volume and a backup location. [What the site needs from storage](../../docs/STORAGE.md) describes both.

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

Change `newTag` in `kustomization.yaml` and apply again. The site backs up its database first, and is away for a few seconds. Open consoles come back after a page reload, and labs keep running on the GNS3 server.

Every build of the main branch has a tag with its commit, such as `sha-1a2b3c4`. Releases have their version. Avoid the tag `main`, because the cluster would not notice that it has changed.

## Remove a site

`kubectl delete -k .` also deletes the data volume's claim. With many storage classes, `local-path` for example, that deletes the data for good. Make a backup first.
