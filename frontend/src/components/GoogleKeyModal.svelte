<script>
  /**
   * Step 2's window for the user's Google API key (the "Google" lyrics tab): what is sent to Google, where to get
   * a key, and saving or removing it. The key goes to the backend and never comes back.
   */
  import { createEventDispatcher } from 'svelte';
  import { deleteGoogleKey, saveGoogleKey } from '../services/api.js';

  export let hasKey = false;

  const dispatch = createEventDispatcher();
  let key = '';
  let accepted = false;
  let working = false;
  let error = '';

  async function run(action) {
    working = true;
    error = '';
    try {
      const result = await action();
      key = '';
      dispatch('saved', { hasKey: result.has_key });
    } catch (err) {
      error = err.message.replace(/^API error \d+: /, '');
    } finally {
      working = false;
    }
  }

  function save() {
    if (key.trim() && accepted && !working) run(() => saveGoogleKey(key.trim()));
  }

  function focusOnOpen(node) { node.focus(); }
</script>

<svelte:window on:keydown={(e) => { if (e.key === 'Escape') dispatch('close'); }} />

<!-- svelte-ignore a11y-click-events-have-key-events a11y-no-static-element-interactions -->
<div class="key-backdrop" on:click={() => dispatch('close')}>
  <!-- svelte-ignore a11y-no-noninteractive-element-interactions -->
  <div class="key-modal" role="dialog" aria-modal="true" aria-labelledby="google-key-title" on:click|stopPropagation>
    <div class="key-header">
      <h2 id="google-key-title">Lyrics with Google</h2>
      <button class="close-btn" on:click={() => dispatch('close')} aria-label="Close">✕</button>
    </div>
    <p>Google's speech recognition can help with languages and accents that Whisper doesn't know well. You need your own
      Google API key.</p>
    <ul>
      <li><b>The vocals of the song are sent to Google</b> over the internet, each time you press "Ask Google".
        Everything else in this app stays on your computer.</li>
      <li>Google may charge you for it, depending on your plan. With a free plan, Google may use what you send to
        improve its products.</li>
      <li>Google's terms apply: you must be 18 or older, and the service is meant for professional or business use.
        In the EU, Switzerland and the UK, Google asks for a paid plan. Read them at
        <span class="address">ai.google.dev/gemini-api/terms</span></li>
    </ul>
    <p>Create a key at <span class="address">aistudio.google.com/apikey</span> and paste it here. It is saved on this
      computer only, not in your songs.</p>

    <form on:submit|preventDefault={save}>
      <input type="password" bind:value={key} use:focusOnOpen autocomplete="off" spellcheck="false"
             placeholder={hasKey ? 'A key is saved. Paste a new one to replace it' : 'Google API key'} aria-label="Google API key" />
      <button class="btn btn-primary" type="submit" disabled={working || !accepted || !key.trim()}>Save key</button>
      <label class="accept"><input type="checkbox" bind:checked={accepted} />
        I'm 18 or older and have read Google's terms.</label>
    </form>
    {#if error}<p class="key-error" role="alert">{error}</p>{/if}
    {#if hasKey}
      <button class="remove-btn" on:click={() => run(deleteGoogleKey)} disabled={working}>Remove the saved key</button>
    {/if}
  </div>
</div>

<style>
  .key-backdrop {
    position: fixed; inset: 0; overscroll-behavior: contain; background: rgba(0, 0, 0, 0.6); z-index: 1000;
    display: flex; align-items: center; justify-content: center; padding: 1rem;
  }
  .key-modal {
    background: #1a1a2a; border: 1px solid #333; border-radius: 10px; width: min(560px, 100%); max-height: 85vh;
    overflow-y: auto; padding: 1.25rem; color: #ccc; font-size: 0.9rem; line-height: 1.5;
  }
  .key-header { display: flex; align-items: center; justify-content: space-between; }
  .key-header h2 { margin: 0; font-size: 1.15rem; color: #e0e0e0; }
  .close-btn { background: none; border: none; color: #aaa; font-size: 1.1rem; cursor: pointer; }
  .close-btn:hover { color: #fff; }
  ul { padding-left: 1.2rem; margin: 0.5rem 0; }
  li { margin-bottom: 0.35rem; }
  .address { color: #4fc3f7; user-select: all; }
  form { display: flex; gap: 0.5rem; flex-wrap: wrap; }
  .accept { flex: 1 1 100%; display: flex; align-items: center; gap: 0.5rem; cursor: pointer; }
  input[type="password"] {
    flex: 1 1 220px; min-width: 0; background: #11111d; color: #e0e0e0; border: 1px solid #333;
    border-radius: 6px; padding: 0.5rem 0.6rem; font-size: 0.9rem;
  }
  input[type="password"]:focus { outline: none; border-color: #1976d2; }
  .key-error { color: #ff8a80; margin: 0.5rem 0 0; }
  .btn { padding: 0.5rem 1rem; border: none; border-radius: 8px; font-size: 0.85rem; cursor: pointer; }
  .btn-primary { background: #1976d2; color: white; }
  .btn:disabled { opacity: 0.5; cursor: not-allowed; }
  .remove-btn {
    background: none; border: none; color: #ff8a80; cursor: pointer; padding: 0; margin-top: 0.75rem;
    font-size: 0.82rem; text-decoration: underline;
  }
</style>
