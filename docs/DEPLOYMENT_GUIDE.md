# Deployment Guide

This covers first-run setup for the lab generator and the learning site, which share their settings. To run the site itself, see [The learning site](LEARNING_SITE.md).

## Recommended setup

Run the installer, which installs the Python requirements and then runs the setup script below:

```bash
python3 install/install.py
```

For scripted use:

```bash
python3 install/install.py --server http://your-gns3-server --host-type alpine --yes
```

To run the setup script on its own:

```bash
python3 install/setup_environment.py
```

The script asks for:

```text
GNS3 server URL
Default endpoint host type
Generated lab output directory
```

Then it creates:

```text
config/app_config.local.json
config/template_overrides.local.json
local_templates_raw.json
local_templates_summary.json
```

It also runs a readiness check when template discovery succeeds.

## Manual setup option

Manual setup is still available if you prefer to edit files yourself.

Create a local app config:

```bash
cp config/app_config.example.json config/app_config.local.json
```

Edit:

```json
"gns3_server": "http://your-gns3-server"
```

Create local template overrides:

```bash
cp config/template_overrides.example.json config/template_overrides.local.json
```

Then update template IDs and settings to match your GNS3 server.

## Scripted template-only setup

If you only want to discover templates and generate override mappings:

```bash
python3 install/discover_gns3_templates.py \
  --server http://your-gns3-server \
  --out-dir .
```

Then:

```bash
python3 install/generate_template_mapping.py \
  --templates local_templates_raw.json \
  --out config/template_overrides.local.json
```

The mapping script creates `config/template_overrides.local.json`; you do not need to copy the example override file first when using this path.

## Print lab requirements

```bash
python3 tools/print_lab_requirements.py \
  --catalog catalogs \
  --scenario ccna_ip_static_route_missing
```

## Check environment readiness

```bash
python3 install/check_environment_readiness.py \
  --catalog catalogs \
  --template-overrides config/template_overrides.local.json
```

## Generator config loading

The generator reads configuration in this order:

```text
Command-line arguments
config/app_config.local.json
Environment variable GNS3_SERVER for server URL only
Built-in safe defaults
```

No personal GNS3 server URL is included.

## Local files are intentionally durable

Do not edit example files directly. Edit local files:

```text
config/app_config.local.json
config/template_overrides.local.json
```

These local files are intended to survive future package updates.

## Endpoint setup

Creating a lab starts its nodes and pushes Cisco and endpoint configs. To only write the endpoint setup files, use either spelling:

```bash
python3 -m netops_labs --scenario <scenario_id> --no-push-endpoints
python3 -m netops_labs --scenario <scenario_id> --skip-endpoints
```
