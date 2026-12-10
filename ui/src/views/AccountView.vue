<!-- ui/src/views/AccountView.vue -->
<template>
  <section class="account">
    <header class="page-header rise">
      <div class="page-header__title">
        <h1 class="headline">Account</h1>
        <p class="page-header__sub">Signed in as {{ user?.username }}</p>
      </div>
    </header>

    <p v-if="isDemo" class="message message--info account__demo">
      <Info :size="18" aria-hidden="true" />
      <span>
        You are signed in to the shared demo account, which every visitor uses. You can add, edit,
        delete, import and export entries; the original demo data is put back when nobody has used
        the demo for 30 minutes. Scanning photos, changing the email or password, deleting all
        entries and deleting the account are turned off for this account.
      </span>
    </p>

    <!-- Details -->
    <div class="account__card panel rise" style="--i: 1">
      <h2 class="account__title">Details</h2>
      <dl class="account__details">
        <dt>Username</dt>
        <dd>{{ user?.username }}</dd>
        <dt>Email</dt>
        <dd>{{ user?.email }}</dd>
      </dl>

      <div v-if="!editingEmail">
        <button
          type="button"
          class="button button--secondary"
          :disabled="isDemo"
          @click="startEmailChange"
        >
          Change email
        </button>
      </div>
      <form v-else class="account__confirm" novalidate @submit.prevent="submitEmailChange">
        <label class="field account__field">
          <span class="field__label">New email</span>
          <input
            ref="emailInput"
            v-model.trim="newEmail"
            class="input"
            type="email"
            autocomplete="email"
            maxlength="254"
            :disabled="changingEmail"
          />
        </label>
        <label class="field account__field">
          <span class="field__label">Password</span>
          <input
            v-model="emailPassword"
            class="input"
            type="password"
            autocomplete="current-password"
            maxlength="128"
            :disabled="changingEmail"
          />
        </label>
        <p v-if="emailError" class="message message--error" role="alert">
          <CircleAlert :size="18" aria-hidden="true" />{{ emailError }}
        </p>
        <div class="account__actions">
          <button
            type="submit"
            class="button button--primary"
            :disabled="changingEmail || !newEmail || !emailPassword"
          >
            {{ changingEmail ? 'Saving…' : 'Save email' }}
          </button>
          <button
            type="button"
            class="button button--secondary"
            :disabled="changingEmail"
            @click="editingEmail = false"
          >
            Cancel
          </button>
        </div>
      </form>
    </div>

    <!-- Your car: name, units and currency -->
    <form
      class="account__card panel rise"
      style="--i: 2"
      novalidate
      aria-labelledby="car-title"
      @submit.prevent="saveCar"
    >
      <h2 id="car-title" class="account__title">Your car</h2>
      <p class="account__text">
        What the car runs on, and the units and currency every page shows and every form takes.
        Changing them changes only how your fill-ups are shown, not the fill-ups themselves. Amounts
        are not converted between currencies.
        <template v-if="manyCars">
          Each car has its own fill-ups and units: choose which one every page shows with Car, in
          the menu.
        </template>
      </p>
      <label class="field account__field">
        <span class="field__label">Name</span>
        <input
          ref="carNameInput"
          v-model="car.name"
          class="input"
          type="text"
          maxlength="60"
          required
          :disabled="savingCar"
        />
      </label>
      <label class="field account__field">
        <span class="field__label">Runs on</span>
        <select
          v-model="car.energy"
          class="select"
          :disabled="savingCar"
          @change="fitUnitsToEnergy"
        >
          <option v-for="o in ENERGY_OPTIONS" :key="o.value" :value="o.value">
            {{ o.label }}
          </option>
        </select>
      </label>
      <div class="account__grid">
        <label class="field">
          <span class="field__label">Distance</span>
          <select v-model="car.distance_unit" class="select" :disabled="savingCar">
            <option v-for="o in DISTANCE_OPTIONS" :key="o.value" :value="o.value">
              {{ o.label }}
            </option>
          </select>
        </label>
        <label class="field">
          <span class="field__label">{{ car.energy === 'electric' ? 'Energy' : 'Fuel' }}</span>
          <select v-model="car.amount_unit" class="select" :disabled="savingCar">
            <option v-for="o in unitOptions.amount" :key="o.value" :value="o.value">
              {{ o.label }}
            </option>
          </select>
        </label>
        <label class="field">
          <span class="field__label">Efficiency</span>
          <select v-model="car.efficiency_unit" class="select" :disabled="savingCar">
            <option v-for="o in unitOptions.efficiency" :key="o.value" :value="o.value">
              {{ o.label }}
            </option>
          </select>
        </label>
        <label class="field">
          <span class="field__label">Currency</span>
          <select v-model="car.currency" class="select" :disabled="savingCar">
            <option v-for="code in currencyCodes" :key="code" :value="code">
              {{ currencyLabel(code) }}
            </option>
          </select>
        </label>
      </div>
      <p v-if="carError" class="message message--error" role="alert">
        <CircleAlert :size="18" aria-hidden="true" />{{ carError }}
      </p>
      <div class="account__actions">
        <button
          type="submit"
          class="button button--primary"
          :disabled="savingCar || !carChanged || !car.name.trim()"
        >
          {{ savingCar ? 'Saving…' : 'Save' }}
        </button>
        <button
          type="button"
          class="button button--secondary"
          :disabled="savingCar || addingCar || vehicleStore.vehicles.length >= MAX_CARS"
          :title="vehicleStore.vehicles.length >= MAX_CARS ? `Up to ${MAX_CARS} cars` : undefined"
          @click="addCar"
        >
          <Plus :size="18" aria-hidden="true" />{{ addingCar ? 'Adding…' : 'Add a car' }}
        </button>
      </div>
    </form>

    <!-- Your data -->
    <div class="account__card panel rise" style="--i: 3">
      <h2 class="account__title">Your data</h2>
      <p class="account__text">
        Download everything TankIQ stores about you (your account details, your cars and all your
        entries) as a JSON file. For a spreadsheet, use Export CSV on the Log page.
      </p>
      <div>
        <button
          type="button"
          class="button button--secondary"
          :disabled="exporting"
          @click="downloadMyData"
        >
          {{ exporting ? 'Preparing…' : 'Download my data' }}
        </button>
      </div>
    </div>

    <!-- Change password -->
    <form
      class="account__card panel rise"
      style="--i: 4"
      novalidate
      aria-labelledby="password-title"
      @submit.prevent="submitPasswordChange"
    >
      <h2 id="password-title" class="account__title">Change password</h2>
      <p class="account__text">
        At least {{ MIN_PASSWORD_LENGTH }} characters; a few words make a strong, memorable
        password. Other browsers signed in to this account will be signed out.
      </p>
      <label class="field account__field">
        <span class="field__label">Current password</span>
        <input
          v-model="currentPassword"
          class="input"
          type="password"
          autocomplete="current-password"
          maxlength="128"
          :disabled="isDemo || changingPassword"
        />
      </label>
      <label class="field account__field">
        <span class="field__label">New password</span>
        <input
          v-model="newPassword"
          class="input"
          type="password"
          autocomplete="new-password"
          maxlength="128"
          :disabled="isDemo || changingPassword"
        />
      </label>
      <label class="field account__field">
        <span class="field__label">Repeat new password</span>
        <input
          v-model="repeatPassword"
          class="input"
          type="password"
          autocomplete="new-password"
          maxlength="128"
          :disabled="isDemo || changingPassword"
        />
      </label>
      <p v-if="passwordError" class="message message--error" role="alert">
        <CircleAlert :size="18" aria-hidden="true" />{{ passwordError }}
      </p>
      <div>
        <button
          type="submit"
          class="button button--primary"
          :disabled="isDemo || changingPassword || !canChangePassword"
        >
          {{ changingPassword ? 'Saving…' : 'Change password' }}
        </button>
      </div>
    </form>

    <!-- Danger zone -->
    <div class="account__card account__card--danger panel rise" style="--i: 5">
      <h2 class="account__title">Danger zone</h2>

      <div class="account__danger-row">
        <div>
          <strong>Delete all entries</strong>
          <p class="account__text">
            Removes every fill-up of {{ carName }}. The car and your account stay.
          </p>
        </div>
        <button
          type="button"
          class="button button--secondary button--danger-text"
          :disabled="isDemo || confirming !== null"
          @click="startConfirm('entries')"
        >
          Delete all entries
        </button>
      </div>

      <div v-if="manyCars" class="account__danger-row">
        <div>
          <strong>Delete this car</strong>
          <p class="account__text">Removes {{ carName }} and all its fill-ups.</p>
        </div>
        <button
          type="button"
          class="button button--secondary button--danger-text"
          :disabled="isDemo || confirming !== null"
          @click="startConfirm('car')"
        >
          Delete this car
        </button>
      </div>

      <div class="account__danger-row">
        <div>
          <strong>Delete account</strong>
          <p class="account__text">
            Removes your account, your cars and all your entries, and signs you out.
          </p>
        </div>
        <button
          type="button"
          class="button button--secondary button--danger-text"
          :disabled="isDemo || confirming !== null"
          @click="startConfirm('account')"
        >
          Delete account
        </button>
      </div>

      <!-- Asks for the password before either action -->
      <form v-if="confirming" class="account__confirm" novalidate @submit.prevent="submitConfirm">
        <p class="account__text">
          <strong>{{ confirmText }}</strong> This cannot be undone. Enter your password to confirm.
        </p>
        <label class="field account__field">
          <span class="field__label">Password</span>
          <input
            ref="confirmInput"
            v-model="confirmPassword"
            class="input"
            type="password"
            autocomplete="current-password"
            maxlength="128"
            :disabled="deleting"
          />
        </label>
        <p v-if="confirmError" class="message message--error" role="alert">
          <CircleAlert :size="18" aria-hidden="true" />{{ confirmError }}
        </p>
        <div class="account__actions">
          <button
            type="submit"
            class="button button--danger"
            :disabled="deleting || !confirmPassword"
          >
            {{ deleting ? 'Deleting…' : confirmButton }}
          </button>
          <button
            type="button"
            class="button button--secondary"
            :disabled="deleting"
            @click="cancelConfirm"
          >
            Cancel
          </button>
        </div>
      </form>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue';
import { useRouter } from 'vue-router';
import { CircleAlert, Info, Plus } from 'lucide-vue-next';
import { storeToRefs } from 'pinia';
import { useAuthStore } from '../stores/authStore';
import { useFuelStore } from '../stores/fuelStore';
import { useVehicleStore } from '../stores/vehicleStore';
import { useToast } from '../composables/useToast';
import type { VehicleSettings } from '../types/Vehicle';
import {
  CURRENCY_CODES,
  DISTANCE_OPTIONS,
  ENERGY_OPTIONS,
  ENERGY_TYPES,
  optionsFor,
  currencyLabel,
} from '../utils/units';
import * as apiService from '../services/api-service';
import { ApiError } from '../services/api-service';

/** The server's rules (app/auth.py); checked here too for a quicker answer. */
const MIN_PASSWORD_LENGTH = 12;

const router = useRouter();
const auth = useAuthStore();
const fuelStore = useFuelStore();
const { user } = storeToRefs(auth);
const { showToast } = useToast();

const isDemo = computed(() => user.value?.is_demo ?? false);

/** A readable message for a failed request. */
function failureText(err: unknown, fallback: string): string {
  if (err instanceof ApiError && err.status === 429) {
    return 'Too many attempts. Please wait a minute and try again.';
  }
  return err instanceof ApiError ? err.message : fallback;
}

// -------------------- Your car --------------------
const vehicleStore = useVehicleStore();

/** The server's limit (MAX_VEHICLES in app/models.py) */
const MAX_CARS = 10;

const manyCars = computed(() => vehicleStore.vehicles.length > 1);
const carName = computed(() => vehicleStore.current?.name ?? 'your car');

/** The shown car's settings, as the form edits them */
function savedCar(): VehicleSettings {
  const v = vehicleStore.current;
  return {
    name: v?.name ?? 'My car',
    energy: v?.energy ?? 'fuel',
    distance_unit: v?.distance_unit ?? 'km',
    amount_unit: v?.amount_unit ?? 'L',
    efficiency_unit: v?.efficiency_unit ?? 'km_per_l',
    currency: v?.currency ?? 'ILS',
  };
}

const car = ref<VehicleSettings>(savedCar());
/** Only the units that suit what the car runs on: kWh for an electric car */
const unitOptions = computed(() => optionsFor(car.value.energy));

/** Switched between fuel and electric: units that no longer fit become the new kind's defaults */
function fitUnitsToEnergy(): void {
  const kind = ENERGY_TYPES[car.value.energy];
  if (!kind.amountUnits.includes(car.value.amount_unit)) {
    car.value.amount_unit = kind.amountUnits[0];
  }
  if (!kind.efficiencyUnits.includes(car.value.efficiency_unit)) {
    car.value.efficiency_unit = kind.efficiencyUnits[0];
  }
}
// Another car chosen in the menu (or added): the form edits that one
watch(
  () => vehicleStore.current?.id,
  () => {
    car.value = savedCar();
    carError.value = '';
  },
);
const savingCar = ref(false);
const carError = ref('');
const carChanged = computed(() => JSON.stringify(car.value) !== JSON.stringify(savedCar()));
// A currency saved outside the list (through the API) still shows
const currencyCodes = computed(() =>
  CURRENCY_CODES.includes(car.value.currency)
    ? CURRENCY_CODES
    : [car.value.currency, ...CURRENCY_CODES],
);

const addingCar = ref(false);
const carNameInput = ref<HTMLInputElement | null>(null);

/** Add a car with the shown car's units, switch to it and let the user name it. */
async function addCar(): Promise<void> {
  carError.value = '';
  addingCar.value = true;
  try {
    const name = `Car ${vehicleStore.vehicles.length + 1}`;
    await vehicleStore.add({ ...savedCar(), name });
    showToast(`Added ${name}: every page now shows it. Give it a name below.`, 'success');
    await nextTick();
    carNameInput.value?.select();
  } catch (err) {
    carError.value = failureText(err, 'Could not add a car. Please try again.');
  } finally {
    addingCar.value = false;
  }
}

async function saveCar(): Promise<void> {
  carError.value = '';
  savingCar.value = true;
  try {
    await vehicleStore.save({ ...car.value, name: car.value.name.trim() });
    car.value = savedCar();
    showToast('Saved: every page now uses these units', 'success');
  } catch (err) {
    carError.value = failureText(err, 'Could not save. Please try again.');
  } finally {
    savingCar.value = false;
  }
}

// -------------------- Export --------------------
const exporting = ref(false);

async function downloadMyData(): Promise<void> {
  exporting.value = true;
  try {
    const data = await apiService.exportAccount();
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `tankiq-export-${data.account.username}-${data.exported_at.slice(0, 10)}.json`;
    link.click();
    URL.revokeObjectURL(url);
  } catch (err) {
    showToast(failureText(err, 'Could not download your data.'), 'error');
  } finally {
    exporting.value = false;
  }
}

// -------------------- Change email --------------------
const editingEmail = ref(false);
const newEmail = ref('');
const emailPassword = ref('');
const changingEmail = ref(false);
const emailError = ref('');
const emailInput = ref<HTMLInputElement | null>(null);

async function startEmailChange(): Promise<void> {
  editingEmail.value = true;
  newEmail.value = '';
  emailPassword.value = '';
  emailError.value = '';
  await nextTick();
  emailInput.value?.focus();
}

async function submitEmailChange(): Promise<void> {
  changingEmail.value = true;
  emailError.value = '';
  try {
    auth.user = await apiService.changeEmail(emailPassword.value, newEmail.value);
    editingEmail.value = false;
    showToast('Email changed.', 'success');
  } catch (err) {
    emailError.value =
      err instanceof ApiError && err.status === 403
        ? 'The password is incorrect.'
        : failureText(err, 'Could not change the email.');
  } finally {
    emailPassword.value = '';
    changingEmail.value = false;
  }
}

// -------------------- Change password --------------------
const currentPassword = ref('');
const newPassword = ref('');
const repeatPassword = ref('');
const changingPassword = ref(false);
const passwordError = ref('');

const canChangePassword = computed(
  () => currentPassword.value.length > 0 && newPassword.value.length > 0,
);

async function submitPasswordChange(): Promise<void> {
  passwordError.value = '';
  if (newPassword.value.length < MIN_PASSWORD_LENGTH) {
    passwordError.value = `The new password must be at least ${MIN_PASSWORD_LENGTH} characters.`;
    return;
  }
  if (newPassword.value !== repeatPassword.value) {
    passwordError.value = 'The new passwords do not match.';
    return;
  }
  changingPassword.value = true;
  try {
    await apiService.changePassword(currentPassword.value, newPassword.value);
    showToast('Password changed. Other browsers have been signed out.', 'success');
    newPassword.value = '';
    repeatPassword.value = '';
  } catch (err) {
    passwordError.value =
      err instanceof ApiError && err.status === 403
        ? 'The current password is incorrect.'
        : failureText(err, 'Could not change the password.');
  } finally {
    // Never keep passwords in the form longer than needed
    currentPassword.value = '';
    changingPassword.value = false;
  }
}

// -------------------- Delete entries / account --------------------
type Confirmable = 'entries' | 'car' | 'account';

const confirming = ref<Confirmable | null>(null);
const confirmPassword = ref('');
const confirmError = ref('');
const deleting = ref(false);
const confirmInput = ref<HTMLInputElement | null>(null);

const confirmText = computed(() => {
  if (confirming.value === 'account') return 'Delete your account and all your entries?';
  if (confirming.value === 'car') return `Delete ${carName.value} and all its fill-ups?`;
  return `Delete all fill-ups of ${carName.value}?`;
});
const confirmButton = computed(() => {
  if (confirming.value === 'account') return 'Delete my account';
  if (confirming.value === 'car') return 'Delete this car';
  return 'Delete all entries';
});

async function startConfirm(what: Confirmable): Promise<void> {
  confirming.value = what;
  confirmPassword.value = '';
  confirmError.value = '';
  await nextTick();
  confirmInput.value?.focus();
}

function cancelConfirm(): void {
  confirming.value = null;
  confirmPassword.value = '';
  confirmError.value = '';
}

async function submitConfirm(): Promise<void> {
  if (!confirming.value || !confirmPassword.value) return;
  deleting.value = true;
  confirmError.value = '';
  try {
    if (confirming.value === 'account') {
      await auth.deleteAccount(confirmPassword.value);
      await router.replace({ name: 'Login' });
      return;
    }
    if (confirming.value === 'car') {
      const name = carName.value;
      await vehicleStore.remove(vehicleStore.currentIdOrThrow(), confirmPassword.value);
      cancelConfirm();
      showToast(`${name} and its fill-ups were deleted.`, 'success');
      return;
    }
    await fuelStore.clearAllEntries(confirmPassword.value);
    cancelConfirm();
    showToast('All entries were deleted.', 'success');
  } catch (err) {
    confirmError.value =
      err instanceof ApiError && err.status === 403
        ? 'The password is incorrect.'
        : failureText(err, 'Could not delete. Please try again.');
    confirmPassword.value = '';
  } finally {
    deleting.value = false;
  }
}
</script>

<style scoped>
.account {
  display: flex;
  flex-direction: column;
  gap: var(--space-lg);
  max-width: 46rem;
}

.account__card {
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
  padding: var(--space-lg);
  border-radius: 18px;
}

.account__card--danger {
  border-color: var(--color-danger);
}

.account__title {
  margin: 0;
  font-size: var(--font-size-lg);
  font-weight: 600;
  color: var(--color-text);
}

.account__card--danger .account__title {
  color: var(--color-danger);
}

.account__text {
  margin: 0;
  font-size: var(--font-size-md);
  line-height: var(--line-height-normal);
  color: var(--color-muted);
}

/* Unit choices: two columns where there is room */
.account__grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr));
  gap: var(--space-md);
}

.account__details {
  display: grid;
  grid-template-columns: max-content 1fr;
  gap: var(--space-sm) var(--space-lg);
  margin: 0;
}

.account__details dt {
  font-size: var(--font-size-sm);
  font-weight: 600;
  color: var(--color-muted);
}

.account__details dd {
  margin: 0;
  font-weight: 500;
  overflow-wrap: anywhere;
}

.account__field {
  max-width: 24rem;
}

.account__danger-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-md);
  padding-top: var(--space-md);
  border-top: 1px solid var(--color-line);
}

.account__confirm {
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
  padding: var(--space-md);
  border-radius: 12px;
  background: var(--color-raised);
}

.account__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-sm);
}

@media (max-width: 768px) {
  .account {
    gap: var(--space-md);
  }

  .account__card {
    padding: var(--space-md);
  }

  .account__danger-row {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>
