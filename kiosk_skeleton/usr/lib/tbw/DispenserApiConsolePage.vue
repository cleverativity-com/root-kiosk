<template>
  <q-page class="kiosk-api-console">
    <header class="kiosk-api-console__header">
      <button type="button" class="kiosk-api-console__back" @click="goBack">Maintenance</button>
      <div>
        <h1>Dispenser API</h1>
        <p>
          Try each local dispenser call. Network calls on this page reach the dispenser. The Wi-Fi
          card on Maintenance still uses the settings API. Dispense, clean, pump, and emergency
          stop move hardware. Saving config writes calibration.
        </p>
      </div>
    </header>

    <div class="kiosk-api-console__list">
      <section v-for="call in calls" :key="call.id" class="kiosk-api-console__call">
        <div class="kiosk-api-console__title">
          <span class="kiosk-api-console__method" :data-method="call.method">{{ call.method }}</span>
          <code>{{ call.path }}</code>
        </div>
        <p>{{ call.summary }}</p>
        <label v-for="field in call.fields" :key="field.name" class="kiosk-api-console__field">
          <span>{{ field.name }}</span>
          <input
            :value="fieldValue(call.id, field.name)"
            inputmode="none"
            autocomplete="off"
            spellcheck="false"
            @focus="focusField(call.id, field.name)"
            @input="onFieldInput(call.id, field.name, $event)"
          />
        </label>
        <label v-if="call.body !== undefined" class="kiosk-api-console__field">
          <span>body</span>
          <textarea
            :value="bodyValue(call.id)"
            rows="4"
            inputmode="none"
            autocomplete="off"
            spellcheck="false"
            @focus="focusBody(call.id)"
            @input="onBodyInput(call.id, $event)"
          />
        </label>
        <button type="button" class="kiosk-api-console__send" :disabled="pendingId === call.id" @click="send(call)">
          {{ pendingId === call.id ? 'Sending' : 'Send' }}
        </button>
        <pre v-if="results[call.id]" class="kiosk-api-console__result">{{ results[call.id] }}</pre>
      </section>
    </div>

    <div class="kiosk-api-console__keyboard">
      <p class="kiosk-api-console__hint">Tap a field, then type with the app keyboard.</p>
      <div class="kiosk-api-console__symbols" role="group" aria-label="JSON symbols">
        <button
          v-for="symbol in jsonSymbols"
          :key="symbol"
          type="button"
          @mousedown.prevent
          @click="appendSymbol(symbol)"
        >
          {{ symbol }}
        </button>
      </div>
      <KioskQwertyKeyboard
        v-model="keyboardValue"
        variant="credentials"
        :maxlength="4000"
        class="kiosk-api-console__keys"
      />
    </div>
  </q-page>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue';
import { useRouter } from 'vue-router';
import KioskQwertyKeyboard from 'src/components/kiosk/KioskQwertyKeyboard.vue';

type ConsoleField = {
  name: string;
  value: string;
  where: 'path' | 'query';
};

type HttpMethod = 'GET' | 'POST' | 'PUT';

type ConsoleCall = {
  id: string;
  method: HttpMethod;
  path: string;
  summary: string;
  body?: string;
  fields: ConsoleField[];
};

type FieldFocus = { callId: string; kind: 'field'; name: string };
type BodyFocus = { callId: string; kind: 'body' };
type ConsoleFocus = FieldFocus | BodyFocus;

const calls: ConsoleCall[] = [
  {
    id: 'health',
    method: 'GET',
    path: '/health',
    summary: 'Process health.',
    fields: [],
  },
  {
    id: 'status',
    method: 'GET',
    path: '/api/v1/machine/status',
    summary: 'Machine, pumps, and the active job.',
    fields: [],
  },
  {
    id: 'emergency-stop',
    method: 'POST',
    path: '/api/v1/machine/emergency-stop',
    summary: 'Stop the machine now.',
    fields: [],
  },
  {
    id: 'dispense',
    method: 'POST',
    path: '/api/v1/dispense',
    summary: 'Start a dispense. Five shots, each 0 to 10, total 1 to 10.',
    body: '{"requestId":"try-dispense","pumpShots":[1,0,0,0,0]}',
    fields: [],
  },
  {
    id: 'dispense-status',
    method: 'GET',
    path: '/api/v1/dispense/{jobId}/status',
    summary: 'Dispense or clean job status. A successful start fills jobId.',
    fields: [{ name: 'jobId', value: '', where: 'path' }],
  },
  {
    id: 'lock',
    method: 'POST',
    path: '/api/v1/pumps/lock',
    summary: 'Lock pumps.',
    body: '{"reason":"try","pumpIds":[1]}',
    fields: [],
  },
  {
    id: 'unlock',
    method: 'POST',
    path: '/api/v1/pumps/unlock',
    summary: 'Unlock pumps.',
    body: '{"pumpIds":[1]}',
    fields: [],
  },
  {
    id: 'clean',
    method: 'POST',
    path: '/api/v1/maintenance/tubes/clean',
    summary: 'Clean tubes. mode is standard.',
    body: '{"requestId":"try-clean","pumpIds":[1],"mode":"standard"}',
    fields: [],
  },
  {
    id: 'pumps-start',
    method: 'POST',
    path: '/api/v1/maintenance/pumps/start',
    summary: 'Run the pumps. direction is forward or reverse.',
    body: '{"direction":"forward"}',
    fields: [],
  },
  {
    id: 'pumps-stop',
    method: 'POST',
    path: '/api/v1/maintenance/pumps/stop',
    summary: 'Stop the maintenance pumps.',
    fields: [],
  },
  {
    id: 'label',
    method: 'POST',
    path: '/api/v1/labels/print',
    summary: 'Print a label.',
    body: '{"requestId":"try-label","dispenseId":"try-dispense","personName":"Try","components":[{"pumpId":1,"name":"A","shots":1}]}',
    fields: [],
  },
  {
    id: 'config-get',
    method: 'GET',
    path: '/api/v1/config',
    summary: 'Read calibration.',
    fields: [],
  },
  {
    id: 'config-put',
    method: 'PUT',
    path: '/api/v1/config',
    summary: 'Save calibration. The sample matches the image default.',
    body: '{"stepsPerMl":1200,"retentionSteps":1000,"dosingFrequencyHz":6400}',
    fields: [],
  },
  {
    id: 'logs',
    method: 'GET',
    path: '/api/v1/logs',
    summary: 'Hardware log. Leave a query empty to omit it.',
    fields: [
      { name: 'afterSeq', value: '', where: 'query' },
      { name: 'limit', value: '', where: 'query' },
      { name: 'minLevel', value: '', where: 'query' },
    ],
  },
  {
    id: 'addresses',
    method: 'GET',
    path: '/api/v1/network/addresses',
    summary: 'Dispenser Wi-Fi and VPN addresses.',
    fields: [],
  },
  {
    id: 'wifi-status',
    method: 'GET',
    path: '/api/v1/network/wifi/status',
    summary: 'Dispenser Wi-Fi status.',
    fields: [],
  },
  {
    id: 'wifi-networks',
    method: 'GET',
    path: '/api/v1/network/wifi/networks',
    summary: 'Dispenser Wi-Fi scan.',
    fields: [],
  },
  {
    id: 'wifi-connect',
    method: 'POST',
    path: '/api/v1/network/wifi/connect',
    summary: 'Connect the dispenser Wi-Fi.',
    body: '{"ssid":"","password":""}',
    fields: [],
  },
];

const jsonSymbols = ['{', '}', '[', ']', ',', ':', '"', '\\'] as const;
const keyboardMax = 4000;

const router = useRouter();
const pendingId = ref<string | null>(null);
const focus = ref<ConsoleFocus | null>(null);
const bodies = reactive<Record<string, string>>({});
const fields = reactive<Record<string, string>>({});
const results = reactive<Record<string, string>>({});

for (const call of calls) {
  if (call.body !== undefined) bodies[call.id] = call.body;
  for (const field of call.fields) fields[fieldKey(call.id, field.name)] = field.value;
}

const keyboardValue = computed({
  get(): string {
    const current = focus.value;
    if (!current) return '';
    if (current.kind === 'body') return bodies[current.callId] ?? '';
    return fields[fieldKey(current.callId, current.name)] ?? '';
  },
  set(value: string): void {
    const current = focus.value;
    if (!current) return;
    const next = value.slice(0, keyboardMax);
    if (current.kind === 'body') bodies[current.callId] = next;
    else fields[fieldKey(current.callId, current.name)] = next;
  },
});

function fieldKey(callId: string, name: string): string {
  return `${callId}:${name}`;
}

function fieldValue(callId: string, name: string): string {
  return fields[fieldKey(callId, name)] ?? '';
}

function bodyValue(callId: string): string {
  return bodies[callId] ?? '';
}

function focusField(callId: string, name: string): void {
  focus.value = { callId, kind: 'field', name };
}

function focusBody(callId: string): void {
  focus.value = { callId, kind: 'body' };
}

function inputValue(event: Event): string {
  const target = event.target;
  if (!(target instanceof HTMLInputElement) && !(target instanceof HTMLTextAreaElement)) return '';
  return target.value;
}

function onFieldInput(callId: string, name: string, event: Event): void {
  focusField(callId, name);
  fields[fieldKey(callId, name)] = inputValue(event).slice(0, keyboardMax);
}

function onBodyInput(callId: string, event: Event): void {
  focusBody(callId);
  bodies[callId] = inputValue(event).slice(0, keyboardMax);
}

function appendSymbol(symbol: string): void {
  if (!focus.value) return;
  keyboardValue.value = `${keyboardValue.value}${symbol}`;
}

function goBack(): void {
  void router.push('/kiosk/maintenance');
}

async function send(call: ConsoleCall): Promise<void> {
  pendingId.value = call.id;
  try {
    let path = call.path;
    const query = new URLSearchParams();
    for (const field of call.fields) {
      const value = fields[fieldKey(call.id, field.name)] ?? '';
      if (field.where === 'path') path = path.split(`{${field.name}}`).join(encodeURIComponent(value));
      else if (value !== '') query.set(field.name, value);
    }
    const suffix = query.toString();
    const url = `/dispenser-api${path}${suffix ? `?${suffix}` : ''}`;
    const hasBody = call.body !== undefined;
    const response = await fetch(url, {
      method: call.method,
      headers: hasBody ? { 'Content-Type': 'application/json' } : undefined,
      body: hasBody ? (bodies[call.id] ?? '') : undefined,
    });
    const text = await response.text();
    results[call.id] = `${response.status} ${response.statusText}\n${text}`;
    if (call.id === 'dispense' || call.id === 'clean') {
      const matched = text.match(/"jobId"\s*:\s*"([^"]+)"/);
      const jobId = matched?.[1];
      if (jobId) fields['dispense-status:jobId'] = jobId;
    }
  } catch (error) {
    results[call.id] = error instanceof Error ? error.message : 'request failed';
  } finally {
    pendingId.value = null;
  }
}
</script>

<style scoped>
.kiosk-api-console {
  display: flex;
  flex-direction: column;
  height: 100vh;
  box-sizing: border-box;
  background: #f4f6f1;
  color: #1c1c1c;
}

.kiosk-api-console__header {
  display: flex;
  gap: 1rem;
  align-items: flex-start;
  padding: 0.75rem 1rem 0.5rem;
}

.kiosk-api-console__header h1 {
  margin: 0;
  font-size: 1.35rem;
}

.kiosk-api-console__header p,
.kiosk-api-console__call p,
.kiosk-api-console__hint {
  margin: 0.25rem 0 0;
  font-size: 0.9rem;
  line-height: 1.35;
}

.kiosk-api-console__back,
.kiosk-api-console__send,
.kiosk-api-console__symbols button {
  min-height: 2.75rem;
  border: 1px solid #7f9b58;
  border-radius: 8px;
  background: #fff;
  color: #3d5228;
  font: inherit;
  font-weight: 600;
}

.kiosk-api-console__back {
  flex: 0 0 auto;
  padding: 0 0.9rem;
}

.kiosk-api-console__list {
  flex: 1 1 auto;
  overflow: auto;
  padding: 0 1rem 1rem;
}

.kiosk-api-console__call {
  margin-top: 0.75rem;
  padding: 0.75rem;
  border: 1px solid #d5d8d0;
  border-radius: 12px;
  background: #fff;
}

.kiosk-api-console__title {
  display: flex;
  gap: 0.6rem;
  align-items: center;
}

.kiosk-api-console__title code {
  font-size: 0.95rem;
  word-break: break-all;
}

.kiosk-api-console__method {
  flex: 0 0 auto;
  padding: 0.15rem 0.45rem;
  border-radius: 6px;
  background: #e7efe0;
  font-size: 0.75rem;
  font-weight: 700;
}

.kiosk-api-console__method[data-method='POST'] {
  background: #f8ead2;
}

.kiosk-api-console__method[data-method='PUT'] {
  background: #dce7f5;
}

.kiosk-api-console__field {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  margin-top: 0.6rem;
  font-size: 0.85rem;
}

.kiosk-api-console__field input,
.kiosk-api-console__field textarea {
  width: 100%;
  box-sizing: border-box;
  padding: 0.55rem 0.7rem;
  border: 1px solid #c5c9c0;
  border-radius: 8px;
  background: #fff;
  color: #1c1c1c;
  font: inherit;
}

.kiosk-api-console__send {
  margin-top: 0.7rem;
  padding: 0 1rem;
}

.kiosk-api-console__send:disabled {
  opacity: 0.6;
}

.kiosk-api-console__result {
  margin: 0.7rem 0 0;
  padding: 0.6rem;
  overflow: auto;
  max-height: 12rem;
  border-radius: 8px;
  background: #1c1c1c;
  color: #f4f6f1;
  font-size: 0.8rem;
  white-space: pre-wrap;
  word-break: break-word;
}

.kiosk-api-console__keyboard {
  flex: 0 0 auto;
  padding: 0.45rem 0.75rem 0.75rem;
  background: #fff;
  border-top: 1px solid #d5d8d0;
}

.kiosk-api-console__symbols {
  display: flex;
  gap: 0.35rem;
  margin: 0.35rem 0 0.5rem;
}

.kiosk-api-console__symbols button {
  flex: 1 1 0;
  min-width: 0;
  padding: 0;
}

.kiosk-api-console__keys {
  --kiosk-surface-lowest: #fff;
  --kiosk-on-surface: #1c1c1c;
  --kiosk-primary: #7f9b58;
  --kiosk-key-font: 1rem;
}
</style>
