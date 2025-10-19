<script>
  import { onMount, tick } from "svelte";
  import { browser } from "$app/environment";
  import GoogleMap from "$lib/GoogleMap.svelte";

  // initial example data you provided (Ubud)
  let prompt = "makan atau restaurant near Ubud";
  let loading = false;
  let error = "";
  let parsedQuery = null;

  // initial places (so map shows immediately)
  let places = [];

  let mapRef;

  // POST /search { prompt } — adjust path/origin if needed
  async function submitPrompt(e) {
    e?.preventDefault();
    error = "";
    if (!prompt || !prompt.trim()) {
      error = "Please enter a prompt.";
      return;
    }
    loading = true;
    try {
      const res = await fetch("http://localhost:9900/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt: prompt.trim() }),
      });
      const j = await res.json();
      if (!res.ok) throw new Error(j.error || j.message || "Server error");

      parsedQuery = j.parsed_query ?? j.parsedQuery ?? parsedQuery;
      // map backend data shape -> our places
      places = (j.places || j.places_sample || []).map((p) => ({
        name: p.name,
        lat: Number(p.lat),
        lng: Number(p.lng),
        rating: p.rating,
        address: p.address || p.vicinity || "",
        maps_link:
          p.maps_link ||
          `https://www.google.com/maps/search/?api=1&query=${p.lat},${p.lng}`,
      }));

      await tick();
      if (mapRef && places.length > 0) mapRef.focusMarkerByIndex(0);
    } catch (err) {
      console.error(err);
      error = err.message || "Failed to search";
    } finally {
      loading = false;
    }
  }

  function focusOn(i) {
    if (mapRef) mapRef.focusMarkerByIndex(i);
  }

  onMount(async () => {
    // optionally focus first after mount
    await tick();
    if (mapRef && places.length > 0) {
      mapRef.focusMarkerByIndex(0);
    }
  });
</script>

<div class="page">
  <div class="card" style="display:flex;flex-direction:column; gap:8px;">
    <form class="controls" on:submit|preventDefault={submitPrompt}>
      <input
        type="text"
        bind:value={prompt}
        placeholder="e.g. makan atau restaurant near Ubud"
      />
      <button type="submit" disabled={loading}
        >{loading ? "Searching..." : "Search"}</button
      >
    </form>

    {#if error}
      <div
        style="color:#b91c1c;padding:8px;border-radius:6px;background:#fff5f5"
      >
        {error}
      </div>
    {/if}

    <div class="meta">
      Parsed: {parsedQuery ? JSON.stringify(parsedQuery) : "-"} · Results: {places.length}
    </div>

    <GoogleMap
      bind:this={mapRef}
      {places}
      style="flex:1; min-height:360px; border-radius:8px; overflow:hidden;"
    />
  </div>

  <div class="card">
    <h3>Places</h3>

    {#if places.length === 0}
      <div style="color:#6b7280">
        No places yet. Submit a prompt to fetch results.
      </div>
    {/if}

    <div style="display:flex;flex-direction:column;gap:8px;margin-top:8px;">
      {#each places as p, i}
        <div
          class="place"
          on:click={() => {
            focusOn(i);
            mapRef.focusMarkerByIndex(i);
          }}
        >
          <div
            style="display:flex;justify-content:space-between;align-items:center;"
          >
            <div><strong>{p.name}</strong></div>
            <div>{p.rating ?? "–"} ⭐</div>
          </div>
          <div style="font-size:0.9rem;color:#555;">{p.address}</div>
          <div style="font-family:monospace;font-size:0.85rem;margin-top:4px;">
            lat: {p.lat}, lng: {p.lng}
          </div>
        </div>
      {/each}
    </div>
  </div>
</div>

<style>
  .page {
    padding: 18px;
    box-sizing: border-box;
    height: calc(100vh - 36px);
    display: grid;
    grid-template-columns: 1fr 380px;
    gap: 12px;
  }
  .card {
    background: #fff;
    border-radius: 8px;
    padding: 12px;
    box-shadow: 0 6px 18px rgba(0, 0, 0, 0.06);
    overflow: auto;
  }
  .controls {
    display: flex;
    gap: 8px;
    margin-bottom: 10px;
  }
  input[type="text"] {
    flex: 1;
    padding: 10px 12px;
    border-radius: 6px;
    border: 1px solid #e5e7eb;
  }
  button {
    padding: 10px 14px;
    border-radius: 6px;
    border: none;
    background: #2563eb;
    color: white;
    cursor: pointer;
  }
  .place {
    padding: 8px;
    border-radius: 6px;
    cursor: pointer;
  }
  .place:hover {
    background: #f6f7fb;
  }
  .meta {
    font-size: 0.9rem;
    color: #444;
    margin-bottom: 8px;
  }
</style>
