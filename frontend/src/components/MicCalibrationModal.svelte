<script>
  // Mic calibration (lib/micCalibration.js): explains the delay, measures it with a tone, lets it be set by hand.
  import { createEventDispatcher } from 'svelte';
  import { MAX_DELAY_MS, TRIALS, summarize } from '../lib/micCalibration.js';

  export let open = false;
  export let delayMs = 0;          // the delay in use now
  export let calibrated = false;   // false: an estimate
  export let speaker = '';         // where the song plays (as the system names it)
  export let mic = '';
  export let measure;              // async (onProgress) => delays in ms (null for a try not heard)

  const dispatch = createEventDispatcher();
  let phase = 'idle';              // idle | measuring | done | failed
  let tries = [];
  let result = null;               // summarize(): { delayMs, good, spreadMs, unsteady }
  let value = 0;                   // the delay to save, also set by hand
  let error = '';

  $: if (open && phase === 'idle') value = delayMs;

  function close() {
    if (phase === 'measuring') return;
    open = false;
    phase = 'idle';
    tries = [];
    result = null;
    error = '';
  }

  async function calibrateNow() {
    phase = 'measuring';
    tries = [];
    result = null;
    error = '';
    try {
      const delays = await measure((i, ms) => { tries = [...tries, ms]; });
      result = summarize(delays);
      if (result) {
        value = result.delayMs;
        phase = 'done';
      } else {
        phase = 'failed';
      }
    } catch (e) {
      error = e?.message || String(e);
      phase = 'failed';
    }
  }

  function save() {
    dispatch('save', { delayMs: Math.round(value) });
    phase = 'idle';
    close();
  }

  function forget() {
    dispatch('save', { delayMs: null });
    phase = 'idle';
    close();
  }
</script>

{#if open}
  <!-- svelte-ignore a11y-click-events-have-key-events a11y-no-noninteractive-element-interactions -->
  <div class="modal-overlay" on:click={close} on:keydown={e => e.key === 'Escape' && close()} role="dialog"
       aria-label="Calibrate the mic" tabindex="-1">
    <!-- svelte-ignore a11y-click-events-have-key-events a11y-no-noninteractive-element-interactions -->
    <div class="modal-content" on:click|stopPropagation role="document">
      <div class="modal-header">
        <h3>🎙️ Calibrate the mic</h3>
        <button class="modal-close" on:click={close} disabled={phase === 'measuring'}>✕</button>
      </div>
      <div class="modal-body">
        <p>
          Your voice reaches the editor a little late: through the speakers, the air, the mic and the pitch detection.
          With Bluetooth speakers or headphones this can be a quarter of a second or more. Then your sung blocks come
          after the notes, and you seem to miss them even when you sing on time.
        </p>
        <p>
          Calibrating measures this delay: the editor plays a short tone {TRIALS} times and listens for it with the mic.
          Your singing is then compared with the right moment of the song. You don't hear your voice any differently.
        </p>
        <ul>
          <li>Use the speakers you sing with, at the volume you sing with.</li>
          <li>Put the mic near them. Headphones: hold the mic to one ear cup.</li>
          <li>Stay quiet for about 5 seconds.</li>
        </ul>

        <div class="device">
          <div><span class="label">Speakers</span> {speaker || 'System default'}</div>
          <div><span class="label">Mic</span> {mic || 'Default'}</div>
          <div><span class="label">Now</span>
            {delayMs} ms
            {#if calibrated}<span class="ok">calibrated</span>{:else}<span class="warn">estimated</span>{/if}
          </div>
        </div>

        {#if phase === 'measuring'}
          <div class="status">Listening… {tries.length} / {TRIALS}
            {#each tries as t}<span class="try" class:miss={t == null}>{t == null ? '—' : `${t} ms`}</span>{/each}
          </div>
        {:else if phase === 'done'}
          <div class="status ok-box">
            Measured: <strong>{result.delayMs} ms</strong> ({result.good} of {TRIALS} tones heard)
            {#if result.unsteady}
              <div class="warn">The tries were {result.spreadMs} ms apart. Try again in a quieter room, or with the mic
                nearer the speakers.</div>
            {/if}
          </div>
        {:else if phase === 'failed'}
          <div class="status fail-box">
            {error || 'The mic didn\'t hear the tone often enough.'} Turn the volume up, put the mic nearer the speakers
            and try again, or set the delay by hand below.
          </div>
        {/if}

        <label class="manual">
          <span>Delay</span>
          <input type="range" min="0" max={MAX_DELAY_MS} step="5" bind:value disabled={phase === 'measuring'} />
          <input type="number" min="0" max={MAX_DELAY_MS} step="5" bind:value disabled={phase === 'measuring'} />
          <span>ms</span>
        </label>
        <p class="hint">By hand: if your sung blocks still come after the notes, make it larger; if they come before,
          smaller. Kept for these speakers and this mic.</p>
      </div>
      <div class="modal-actions">
        {#if calibrated}
          <button class="btn btn-secondary left" on:click={forget} disabled={phase === 'measuring'}
                  title="Use the estimate again">Forget</button>
        {/if}
        <button class="btn btn-secondary" on:click={close} disabled={phase === 'measuring'}>Cancel</button>
        <button class="btn btn-secondary" on:click={calibrateNow} disabled={phase === 'measuring'}>
          {phase === 'done' || phase === 'failed' ? 'Try again' : 'Calibrate now'}
        </button>
        <button class="btn btn-primary" on:click={save} disabled={phase === 'measuring'}>Save</button>
      </div>
    </div>
  </div>
{/if}

<style>
  .modal-overlay {
    position: fixed; inset: 0; background: rgba(0,0,0,0.6);
    display: flex; align-items: center; justify-content: center; z-index: 1000;
  }
  .modal-content {
    background: #1e1e1e; border: 1px solid #444; border-radius: 10px; padding: 1.5rem;
    width: min(560px, 92vw); color: #eee; font-size: 0.9rem;
    display: flex; flex-direction: column; gap: 1rem;
  }
  .modal-header { display: flex; align-items: center; justify-content: space-between; }
  .modal-header h3 { margin: 0; font-size: 1.05rem; }
  .modal-close { background: none; border: none; color: #aaa; font-size: 1.1rem; cursor: pointer; padding: 0 4px; }
  .modal-close:hover { color: #fff; }
  .modal-body { display: flex; flex-direction: column; gap: 0.75rem; }
  .modal-body p { margin: 0; line-height: 1.55; color: #ccc; }
  ul { margin: 0; padding-left: 1.2rem; color: #ccc; line-height: 1.55; }
  .device {
    background: #111; border: 1px solid #333; border-radius: 8px; padding: 0.7rem 0.9rem;
    display: flex; flex-direction: column; gap: 0.25rem;
  }
  .label { display: inline-block; width: 5.5rem; color: #888; }
  .ok { color: #4ade80; margin-left: 0.4rem; }
  .warn { color: #fbbf24; margin-left: 0.4rem; }
  .status { padding: 0.6rem 0.9rem; border-radius: 8px; background: #111; border: 1px solid #333; }
  .ok-box { border-color: #2f6f45; }
  .ok-box .warn { margin: 0.35rem 0 0; }
  .fail-box { border-color: #7f3434; color: #fca5a5; }
  .try { margin-left: 0.6rem; color: #9ca3af; font-variant-numeric: tabular-nums; }
  .try.miss { color: #f87171; }
  .manual { display: flex; align-items: center; gap: 0.6rem; }
  .manual input[type="range"] { flex: 1; }
  .manual input[type="number"] {
    width: 4.5rem; background: #111; color: #eee; border: 1px solid #444; border-radius: 4px; padding: 2px 4px;
  }
  .hint { font-size: 0.78rem; }
  .modal-actions { display: flex; justify-content: flex-end; gap: 0.6rem; padding-top: 0.25rem; }
  .left { margin-right: auto; }
  .btn { padding: 0.45rem 1rem; border-radius: 6px; border: none; cursor: pointer; font-size: 0.88rem; font-weight: 500; }
  .btn:disabled { opacity: 0.5; cursor: default; }
  .btn-secondary { background: #333; color: #ccc; }
  .btn-secondary:hover:not(:disabled) { background: #444; }
  .btn-primary { background: #238636; color: #fff; }
  .btn-primary:hover:not(:disabled) { background: #2ea043; }
</style>
