/**
 * Frontend scenario state (stage 7 of the guide).
 *
 * The shape mirrors the guide's `ScenarioState`: everything the user enters
 * lives in one object that is later sent to the backend as a single request.
 * Business logic is intentionally absent here — only simple setters.
 */
import { create } from 'zustand';

import type { VehicleType } from '../components/VehicleType';

export type DirectionMode = 'both' | 'any_one';
export type ScenarioMode = 'A' | 'B';

/** Per-field settings from wizard step 2. */
export interface FieldSetting {
  priority: number;
  snowDepthCm?: number;
  deadline?: string;
  directionMode: DirectionMode;
}

/** A point on the map with an optional snap result. */
export interface MapPoint {
  id: string;
  lng: number;
  lat: number;
  nodeId?: number;
  reachable?: boolean;
}

export type DepotPoint = MapPoint;
export type FinishPoint = MapPoint;

/** A snow dump also needs an unload duration. */
export interface DumpPoint {
  id: string;
  lng: number;
  lat: number;
  unloadMinutes: number;
  nodeId?: number;
}

/** Solver settings from wizard step 5. */
export interface ScenarioSettings {
  mode: ScenarioMode;
  objective: string;
  timeLimitSec: number;
  seed: number;
}

/** One vehicle's geometry inside a solve result. */
export interface VehicleRoute {
  vehicleId: string;
  coordinates: [number, number][];
}

/**
 * Placeholder for the future solve reply.
 *
 * There is no solve endpoint on the current backend yet, so these fields are
 * an assumption derived from the guide's result screen, not verified API.
 */
export interface SolveResult {
  status: 'complete' | 'no_route';
  distanceM?: number;
  durationS?: number;
  message?: string;
  vehicles?: VehicleRoute[];
}

/** The guide's `ScenarioState` payload. */
export interface ScenarioState {
  projectId: string | null;
  selectedFieldIds: string[];
  selectedEdgeIds: string[];
  fieldSettings: Record<string, FieldSetting>;
  depots: DepotPoint[];
  finishes: FinishPoint[];
  dumps: DumpPoint[];
  vehicleTypes: VehicleType[];
  settings: ScenarioSettings;
  jobId: string | null;
  result: SolveResult | null;
}

interface ScenarioActions {
  setProjectId: (projectId: string | null) => void;
  toggleFieldId: (id: string) => void;
  setSelectedFieldIds: (ids: string[]) => void;
  toggleEdgeId: (id: string) => void;
  setFieldSetting: (id: string, setting: FieldSetting) => void;
  removeFieldSetting: (id: string) => void;
  addDepot: (point: DepotPoint) => void;
  removeDepot: (id: string) => void;
  addFinish: (point: FinishPoint) => void;
  removeFinish: (id: string) => void;
  addDump: (point: DumpPoint) => void;
  removeDump: (id: string) => void;
  addVehicleType: (vehicle: VehicleType) => void;
  updateVehicleType: (id: string, patch: Partial<Omit<VehicleType, 'id'>>) => void;
  removeVehicleType: (id: string) => void;
  setSettings: (patch: Partial<ScenarioSettings>) => void;
  setJobId: (jobId: string | null) => void;
  setResult: (result: SolveResult | null) => void;
  resetScenario: () => void;
}

type ScenarioStore = ScenarioState & ScenarioActions;

function createInitialState(): ScenarioState {
  return {
    projectId: null,
    selectedFieldIds: [],
    selectedEdgeIds: [],
    fieldSettings: {},
    depots: [],
    finishes: [],
    dumps: [],
    vehicleTypes: [],
    settings: {
      mode: 'A',
      objective: 'min_time',
      timeLimitSec: 60,
      seed: 42,
    },
    jobId: null,
    result: null,
  };
}

function toggleId(ids: string[], id: string): string[] {
  return ids.includes(id) ? ids.filter((item) => item !== id) : [...ids, id];
}

export const useScenarioStore = create<ScenarioStore>((set) => ({
  ...createInitialState(),

  setProjectId: (projectId) => set({ projectId }),

  toggleFieldId: (id) =>
    set((state) => ({ selectedFieldIds: toggleId(state.selectedFieldIds, id) })),
  setSelectedFieldIds: (selectedFieldIds) => set({ selectedFieldIds }),

  toggleEdgeId: (id) =>
    set((state) => ({ selectedEdgeIds: toggleId(state.selectedEdgeIds, id) })),

  setFieldSetting: (id, setting) =>
    set((state) => ({ fieldSettings: { ...state.fieldSettings, [id]: setting } })),
  removeFieldSetting: (id) =>
    set((state) => {
      const next = { ...state.fieldSettings };
      delete next[id];
      return { fieldSettings: next };
    }),

  addDepot: (point) => set((state) => ({ depots: [...state.depots, point] })),
  removeDepot: (id) =>
    set((state) => ({ depots: state.depots.filter((point) => point.id !== id) })),

  addFinish: (point) => set((state) => ({ finishes: [...state.finishes, point] })),
  removeFinish: (id) =>
    set((state) => ({ finishes: state.finishes.filter((point) => point.id !== id) })),

  addDump: (point) => set((state) => ({ dumps: [...state.dumps, point] })),
  removeDump: (id) =>
    set((state) => ({ dumps: state.dumps.filter((point) => point.id !== id) })),

  addVehicleType: (vehicle) =>
    set((state) => ({ vehicleTypes: [...state.vehicleTypes, vehicle] })),
  updateVehicleType: (id, patch) =>
    set((state) => ({
      vehicleTypes: state.vehicleTypes.map((vehicle) =>
        vehicle.id === id ? { ...vehicle, ...patch } : vehicle,
      ),
    })),
  removeVehicleType: (id) =>
    set((state) => ({
      vehicleTypes: state.vehicleTypes.filter((vehicle) => vehicle.id !== id),
    })),

  setSettings: (patch) =>
    set((state) => ({ settings: { ...state.settings, ...patch } })),

  setJobId: (jobId) => set({ jobId }),
  setResult: (result) => set({ result }),
  resetScenario: () => set(createInitialState()),
}));
