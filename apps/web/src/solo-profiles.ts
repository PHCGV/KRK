import { get, post } from './api';

export interface LocalProfile { id: string; name: string }

export async function listProfiles(signal?: AbortSignal) {
  const { profiles } = await get<{ profiles: LocalProfile[] }>('/api/profiles', signal);
  return profiles;
}

export function createProfile(name: string) {
  return post<LocalProfile>('/api/profiles', { name });
}

export function profileOptions(profiles: LocalProfile[]) {
  const counts = new Map<string, number>();
  for (const { name } of profiles) counts.set(name, (counts.get(name) ?? 0) + 1);
  return profiles.map(({ id, name }) => ({
    id, label: (counts.get(name) ?? 0) > 1 ? `${name} · ${id}` : name,
  }));
}

interface ProfilePickerState {
  profiles: LocalProfile[];
  selectedId: string;
  name: string;
  loading: boolean;
  creating: boolean;
  listError?: string;
  createError?: string;
  created?: boolean;
}

type Action =
  | { type: 'loading' | 'creating' }
  | { type: 'listed'; profiles: LocalProfile[] }
  | { type: 'list-error' | 'create-error'; message: string }
  | { type: 'selected'; id: string }
  | { type: 'typed'; name: string }
  | { type: 'created'; profile: LocalProfile };

export function initialProfilePicker(selectedId = ''): ProfilePickerState {
  return { profiles: [], selectedId, name: '', loading: true, creating: false };
}

export function reduceProfiles(state: ProfilePickerState, action: Action): ProfilePickerState {
  switch (action.type) {
    case 'loading': return { ...state, loading: true, listError: undefined };
    case 'listed': return { ...state, loading: false, profiles: action.profiles };
    case 'list-error': return { ...state, loading: false, listError: action.message };
    case 'selected': return { ...state, selectedId: action.id };
    case 'typed': return { ...state, name: action.name, createError: undefined, created: false };
    case 'creating': return { ...state, creating: true, createError: undefined, created: false };
    case 'created': return { ...state, creating: false, created: true, name: '',
      profiles: [action.profile, ...state.profiles.filter(profile => profile.id !== action.profile.id)] };
    case 'create-error': return { ...state, creating: false, createError: action.message };
  }
}
