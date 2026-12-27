<!--
  A picture of separate networks, written in a lesson as:

    ```networks
    title: One switch, two separate networks
    VLAN 10, users | 192.168.10.0/24 | Gateway .1 | USER_PC .100
    caption: Devices reach each other directly only inside the same color.
    ```
-->
<script lang="ts">
  let { source }: { source: string } = $props();

  const lines = $derived(source.split('\n').filter((line) => line.trim()));
  const labelled = (label: string) =>
    lines.find((line) => line.startsWith(`${label}: `))?.slice(label.length + 2) ?? '';
  const groups = $derived(
    lines
      .filter((line) => line.includes('|'))
      .map((line) => {
        const [name, network, ...devices] = line.split('|').map((part) => part.trim());
        return { name, network, devices };
      })
  );
</script>

<figure>
  <p class="title">{labelled('title')}</p>
  <div class="groups">
    {#each groups as group}
      <div class="group">
        <p class="name">{group.name}</p>
        <p class="network">{group.network}</p>
        <div class="devices">
          {#each group.devices as device}<code>{device}</code>{/each}
        </div>
      </div>
    {/each}
  </div>
  <figcaption class="muted">{labelled('caption')}</figcaption>
</figure>

<style>
  figure {
    margin: 26px 0;
    padding: 24px;
    border-radius: 16px;
    background: var(--surface);
  }
  .title {
    margin-bottom: 10px;
    font-weight: 650;
  }
  .groups {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(230px, 100%), 1fr));
    gap: 14px;
  }
  .group {
    --dark: #08282c;
    padding: 16px;
    border-radius: 12px;
    background: #bfe9ed;
    color: var(--dark);
  }
  .group:nth-child(3n + 2) {
    --dark: #2d2203;
    background: #f8dc8c;
  }
  .group:nth-child(3n) {
    --dark: #2a1744;
    background: #ddd0fa;
  }
  .name {
    font-weight: 700;
  }
  .network,
  figcaption {
    font-size: 15px;
  }
  figcaption {
    margin-top: 12px;
  }
  .devices {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 14px;
  }
  code {
    padding: 9px 12px;
    border-radius: 7px;
    background: #fff;
    font-size: 14px;
    line-height: 1.5;
  }
  code:first-child {
    background: var(--dark);
    color: #fff;
  }
</style>
