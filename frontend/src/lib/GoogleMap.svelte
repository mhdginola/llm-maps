<script>
  import { onMount, onDestroy } from "svelte";
  import { browser } from "$app/environment";
  import { setOptions, importLibrary } from "@googlemaps/js-api-loader";

  export let places = []; // [{ name, lat, lng, rating, address, maps_link, place_id? }]
  export let center = null;

  const GOOGLE_API_KEY = import.meta.env.VITE_GOOGLE_MAPS_API_KEY;

  let mapContainer;
  let map = null;
  let markers = []; // holds AdvancedMarkerElement instances
  let infowindow = null;
  let googleMapsReady = false;

  // Load using new functional API
  async function loadGoogleMaps() {
    if (!browser) throw new Error("Not in browser");
    if (window.google && window.google.maps) {
      googleMapsReady = true;
      return window.google.maps;
    }

    // set loader options (API key, version, etc)
    setOptions({
      key: GOOGLE_API_KEY,
      version: "weekly",
      // other options if needed
    });

    // import the maps core library and the marker library (for AdvancedMarkerElement)
    // importLibrary returns a promise that resolves when the library is loaded.
    // We call both; marker may depend on maps, but importLibrary handles that.
    await importLibrary("maps");
    await importLibrary("marker");

    // at this point window.google.maps should be available
    if (window.google && window.google.maps) {
      googleMapsReady = true;
      return window.google.maps;
    }
    throw new Error("google.maps not available after importLibrary");
  }

  // create the Map instance
  async function createMap() {
    if (!browser) return;
    const maps = await loadGoogleMaps(); // ensures google.maps is ready

    const initialCenter =
      center ??
      (places.length
        ? { lat: Number(places[0].lat), lng: Number(places[0].lng) }
        : { lat: -8.508, lng: 115.263 });

    // use the Map constructor from the global namespace
    map = new maps.Map(mapContainer, {
      center: initialCenter,
      zoom: 14,
      streetViewControl: false,
      mapTypeControl: false,
      mapId: import.meta.env.VITE_GOOGLE_MAPS_API_KEY,
    });

    // InfoWindow still available in maps namespace
    infowindow = new maps.InfoWindow();
    renderMarkers(); // initial render
  }

  function buildInfoHtml(p) {
    return `
      <div style="min-width:210px">
        <strong>${escapeHtml(p.name)}</strong><br/>
        ${p.rating ? `Rating: ${escapeHtml(String(p.rating))} ⭐<br/>` : ""}
        ${p.address ? `<div style="font-size:0.9em;color:#444">${escapeHtml(p.address)}</div>` : ""}
        <div style="margin-top:6px"><a href="${p.maps_link}" target="_blank" rel="noreferrer">Open in Google Maps</a></div>
      </div>
    `;
  }

  function escapeHtml(s = "") {
    return String(s)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }

  // Render AdvancedMarkerElement markers
  function renderMarkers() {
    if (!map || !googleMapsReady) return;
    // clear old markers
    markers.forEach((m) => {
      try {
        m.setMap(null);
      } catch (e) {
        /* ignore */
      }
    });
    markers = [];

    // use AdvancedMarkerElement from google.maps.marker
    const markerLib = window.google.maps.marker;
    const { AdvancedMarkerElement } = markerLib || {};

    if (!AdvancedMarkerElement) {
      console.warn("AdvancedMarkerElement not available, markers won't render");
      return;
    }

    places.forEach((p, i) => {
      const pos = { lat: Number(p.lat), lng: Number(p.lng) };

      // create AdvancedMarkerElement
      const marker = new AdvancedMarkerElement({
        map,
        position: pos,
        title: p.name,
      });

      // Add click listener: open InfoWindow anchored to marker
      marker.addListener("click", () => {
        const content = buildInfoHtml(p);
        infowindow.setContent(content);
        infowindow.open(map, marker);
      });

      markers.push(marker);
    });

    // Fit bounds if multiple places
    if (places.length > 1) {
      const bounds = new window.google.maps.LatLngBounds();
      places.forEach((p) =>
        bounds.extend({ lat: Number(p.lat), lng: Number(p.lng) })
      );
      map.fitBounds(bounds, 80);
    } else if (places.length === 1) {
      map.setCenter({ lat: Number(places[0].lat), lng: Number(places[0].lng) });
      map.setZoom(15);
    }
  }

  // robust focusing: accepts index or place_id or name
  async function focusMarkerByIndex(idOrIndex) {
    // ensure map + markers ready
    for (let i = 0; i < 50 && (!map || markers.length === 0); i++) {
      await new Promise((r) => setTimeout(r, 20));
    }
    if (!map) return;

    // find marker by index or place_id/name
    let marker;
    let place;
    if (typeof idOrIndex === "number") {
      place = places[idOrIndex];
      marker = markers[idOrIndex];
    } else {
      place = places.find(
        (p) => p.place_id === idOrIndex || p.name === idOrIndex
      );
      marker = markers.find((m) => {
        // AdvancedMarkerElement doesn't expose place directly; compare position
        try {
          const pPos = m.getPosition();
          return (
            pPos &&
            place &&
            pPos.lat() === Number(place.lat) &&
            pPos.lng() === Number(place.lng)
          );
        } catch (_) {
          return false;
        }
      });
    }

    if (!place) return;

    const pos = { lat: Number(place.lat), lng: Number(place.lng) };
    map.panTo(pos);
    setTimeout(() => map.setZoom(15), 120);

    const content = buildInfoHtml(place);
    if (marker) {
      infowindow.setContent(content);
      infowindow.open(map, marker);
    } else {
      infowindow.setContent(content);
      infowindow.setPosition(pos);
      infowindow.open(map);
    }
  }

  // reactive: re-render on places change
  $: if (map && googleMapsReady) {
    renderMarkers();
  }

  onMount(async () => {
    if (!browser) return;
    try {
      await createMap();
    } catch (err) {
      console.error("Google Maps load/create error:", err);
    }
  });

  onDestroy(() => {
    markers.forEach((m) => {
      try {
        m.setMap(null);
      } catch (_) {}
    });
    markers = [];
    map = null;
    infowindow = null;
  });

  export { focusMarkerByIndex };
</script>

<div class="mapbox" bind:this={mapContainer}></div>

<style>
  .mapbox {
    width: 100%;
    height: 100%;
    min-height: 360px;
    border-radius: 8px;
    overflow: hidden;
  }
</style>
