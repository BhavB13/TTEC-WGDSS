export type DataState = "LIVE" | "DELAYED" | "REPLAY";
export type Risk = "NORMAL" | "WATCH" | "PREPARE" | "ACT";
export type FieldName =
  | "current_demand_mw"
  | "spinning_reserve_mw"
  | "online_capacity_mw"
  | "available_capacity_mw"
  | "temperature_c";

export interface FieldView {
  value: number | null;
  observed_at: string | null;
  state: DataState;
  held_back: string[];
}

export interface HourView {
  hour: string;
  hours_ahead: number;
  expected_mw: number;
  lower_mw: number;
  upper_mw: number;
  margin_mw: number | null;
  chance_short_percent: number | null;
  risk: Risk | null;
  planned_capacity_mw: number | null;
  planned_margin_mw: number | null;
  planned_chance_short_percent: number | null;
  planned_risk: Risk | null;
}

export interface ActionView {
  block_id: string;
  label: string;
  units: number;
  total_mw: number;
  start_at: string;
  online_at: string;
  status: "PLANNED" | "STARTING" | "CHECK" | "UNKNOWN";
  counted: boolean;
}

export interface Block {
  id: string;
  label: string;
  unit_mw: number;
  available_units: number;
  lead_minutes: number;
  confirmed: boolean;
}

export interface Overview {
  state: DataState;
  reason: string;
  simulated: boolean;
  fields: Record<FieldName, FieldView>;
  reserve_target_mw: number;
  rules_confirmed: boolean;
  risk_as_of: string | null;
  risk_reason: string | null;
  /** First hour a new start could cover. The highest chances count from here. */
  helped_from: string | null;
  /** Risky hours before that: if nothing starts, and even with the shared plan. */
  early_risk_hours: string[];
  too_late_hours: string[];
  forecast: {
    available: boolean;
    reason: string | null;
    made_at: string | null;
    demand_known_through: string | null;
    weather_used: boolean | null;
    model_version: string | null;
    peak: HourView | null;
    hours: HourView[];
  };
  plan: {
    version: number;
    saved_at: string | null;
    author: string | null;
    note: string;
    actions: ActionView[];
    problems: string[];
    highest_chance_percent: number | null;
    short_by_mw: number | null;
  };
  suggestion: {
    available: boolean;
    reason: string | null;
    needed: boolean;
    actions: ActionView[];
    highest_chance_before_percent: number | null;
    highest_chance_after_percent: number | null;
    short_by_mw: number;
  };
  blocks: Block[];
  replay_day: string | null;
  scada_problem: string | null;
  weather_problem: string | null;
}

export interface PlanInput {
  block_id: string;
  units: number;
  start_at: string;
}

export interface PlanTest {
  simulated: boolean;
  actions: ActionView[];
  hours: {
    hour: string;
    capacity_mw: number;
    margin_mw: number;
    chance_short_percent: number;
    risk: Risk;
  }[];
  highest_chance_percent: number;
  short_by_mw: number;
  problems: string[];
}

export interface Point {
  at: string;
  value: number;
}

export interface DayRecord {
  day: string;
  fields: Partial<Record<FieldName, { detail: string; points: Point[]; highest: Point }>>;
  hourly_demand: Point[];
  forecasts: {
    made_at: string;
    weather_used: boolean;
    hours: { at: string; expected_mw: number; lower_mw: number; upper_mw: number }[];
  }[];
  plans: {
    saved_at: string;
    author: string;
    note: string;
    actions: { block_id: string; units: number; start_at: string }[];
  }[];
}

export interface StoredDay {
  day: string;
  hours: number;
}

export interface ModelStatus {
  available: boolean;
  reason: string | null;
  version: string | null;
  trained_from: string | null;
  trained_through: string | null;
  uses_weather: boolean | null;
  tested_error_mw: Record<string, number>;
  last_week_error_mw: Record<string, number>;
  point_weights: { id: string; name: string; weight_percent: number }[];
  weight_source: string | null;
  weight_reason: string | null;
  weather_updated_at: string | null;
  weather_problem: string | null;
  training_now: boolean;
  training_problem: string | null;
}

export interface AccuracyRow {
  horizon_hours: number;
  forecasts: number;
  mean_error_mw: number;
  inside_range_percent: number;
}

export interface TelemetryStatus {
  fields: {
    field: FieldName;
    tag: string;
    state: DataState;
    value: number | null;
    observed_at: string | null;
    age_seconds: number | null;
    quality: string | null;
    held_back: string[];
    accepted_readings: number;
    rejected_readings: number;
  }[];
  collector: {
    enabled: boolean;
    running: boolean;
    last_attempt_at: string | null;
    last_success_at: string | null;
    consecutive_failures: number;
    last_error: string | null;
    malformed_records: number;
    unknown_tags: number;
  };
  missing_demand_hours_24h: string[];
}

export type Role = "viewer" | "engineer" | "admin";
export interface Me {
  username: string;
  name: string;
  role: Role;
  /** Falls back to viewer after a shift, until the password is given again. */
  allowed: Role;
}
export interface AccessState {
  setup_needed: boolean;
  setup_here: boolean;
  person: Me | null;
}
export interface Account {
  id: number;
  username: string;
  name: string;
  role: Role;
  active: boolean;
}
export interface ActivityRow {
  at: string;
  who: string;
  what: string;
}
export interface ProgramStatus {
  version: string;
  installed: boolean;
  database_bytes: number | null;
  free_bytes: number | null;
  low_disk: boolean;
  last_backup: string | null;
  backup_folder: string | null;
  backup_problem: string | null;
  https_address: string | null;
  https_problem: string | null;
  fingerprint: string | null;
  own_certificate: boolean;
  certificate_expires: string | null;
}
export type SettingValue = string | number | boolean;
export type SettingValues = Record<string, SettingValue>;
export interface SettingsView {
  values: SettingValues;
  instance: string;
  secrets_set: Record<string, boolean>;
  fixed: string[];
  tags: Record<FieldName, string>;
}
export interface ScadaTest {
  simulated: boolean;
  malformed: number;
  other_tags: string[];
  fields: {
    field: FieldName;
    tag: string;
    readings: number;
    newest_at: string | null;
    newest_value: number | null;
  }[];
}
